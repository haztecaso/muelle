"""The agent: runs jobs of a fixed list of actions and answers for them over HTTP.

The same process serves every executor transport (ADR 0003):

- a **unix socket** for the executor on the same host: who may connect is the
  socket's permissions;
- **mutual TLS** for another host: both sides present a self-signed certificate
  and each pins the other's, so there is no CA and nothing to resolve.

API (JSON, `Content-Type: application/json`):

    POST /jobs            {"id", "ts", "action", "params"}  202 {"id", "state"}
    GET  /jobs/<id>       the job record (muelle.jobs)
    GET  /jobs/<id>/log   text/plain

A submission carries the submitter's clock (`ts`, seconds since the epoch);
one further than `max_skew` from the agent's is refused, and an id is used once
(`O_EXCL`), so a captured submission cannot be replayed. The agent never
executes what the request says, only an action it knows, whose parameters the
action validates.
"""

import json
import re
import socketserver
import ssl
import sys
import time
import traceback
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .jobs import JobError, JobExists, JobNotFound, JobStore, check_id
from .sites import ActionError

PROTOCOL = 1
MAX_BODY = 64 * 1024


class JobContext:
    """What an action may do besides returning a result: write to the job's log."""

    def __init__(self, jobs: JobStore, id: str) -> None:
        self._jobs, self.id = jobs, id

    def log(self, line: str) -> None:
        self._jobs.append_log(self.id, line)


type Action = Callable[[dict[str, Any], JobContext], dict[str, Any]]


class AgentError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


class Agent:
    """Accepts jobs and runs them in a thread pool; `workers=0` runs them inline (tests, one-shot use)."""

    def __init__(
        self,
        jobs: JobStore,
        actions: Mapping[str, Action],
        *,
        max_skew: int = 300,
        workers: int = 4,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.jobs, self.actions, self.max_skew, self.clock = jobs, actions, max_skew, clock
        self._pool = ThreadPoolExecutor(max_workers=workers) if workers else None

    def recover(self) -> None:
        """Jobs left unfinished by a stopped agent will never finish: records say so."""
        for id in self.jobs.unfinished():
            self.jobs.append_log(id, "agent restarted while the job was unfinished")
            self.jobs.finish(id, None, "agent restarted")

    def submit(self, body: object) -> dict[str, Any]:
        if not isinstance(body, dict) or body.keys() != {"id", "ts", "action", "params"}:
            raise AgentError(400, "body must be an object with id, ts, action and params")
        id, ts, action, params = body["id"], body["ts"], body["action"], body["params"]
        if not isinstance(id, str) or not isinstance(action, str) or not isinstance(params, dict):
            raise AgentError(400, "id and action must be strings, params an object")
        if isinstance(ts, bool) or not isinstance(ts, int | float):
            raise AgentError(400, "ts must be a number")
        if abs(self.clock() - ts) > self.max_skew:
            raise AgentError(403, "timestamp out of range")
        if action not in self.actions:
            raise AgentError(400, f"unknown action {action!r}")
        try:
            check_id(id)
            self.jobs.create(id, action, params)
        except JobExists as e:
            raise AgentError(409, str(e)) from None
        except JobError as e:
            raise AgentError(400, str(e)) from None
        if self._pool:
            self._pool.submit(self._run, id)
        else:
            self._run(id)
        return {"id": id, "state": self.jobs.get(id)["state"]}

    def _run(self, id: str) -> None:
        record = self.jobs.get(id)
        self.jobs.start(id)
        try:
            result = self.actions[record["action"]](record["params"], JobContext(self.jobs, id))
        except ActionError as e:
            self.jobs.append_log(id, f"refused: {e}")
            self.jobs.finish(id, None, str(e))
        except Exception:
            self.jobs.append_log(id, traceback.format_exc())
            self.jobs.finish(id, None, "internal error")
        else:
            self.jobs.finish(id, result, None)

    def get(self, id: str) -> dict[str, Any]:
        try:
            return self.jobs.get(id)
        except JobNotFound as e:
            raise AgentError(404, str(e)) from None
        except JobError as e:
            raise AgentError(400, str(e)) from None

    def shutdown(self) -> None:
        if self._pool:
            self._pool.shutdown(wait=True)


JOB = re.compile(r"/jobs/([^/]+)(/log)?")


def handler_for(agent: Agent) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        timeout = 30

        def _send(self, status: int, body: bytes, content_type: str = "application/json") -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status: int, data: object) -> None:
            self._send(status, json.dumps(data).encode() + b"\n")

        def _fail(self, e: AgentError) -> None:
            self._json(e.status, {"error": str(e)})

        def do_POST(self) -> None:
            try:
                if self.path != "/jobs":
                    raise AgentError(404, "not found")
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= MAX_BODY:
                    raise AgentError(413 if length else 400, "bad body size")
                try:
                    body = json.loads(self.rfile.read(length))
                except ValueError:
                    raise AgentError(400, "invalid JSON") from None
                self._json(202, agent.submit(body))
            except AgentError as e:
                self._fail(e)

        def do_GET(self) -> None:
            try:
                if self.path == "/":
                    return self._json(200, {"protocol": PROTOCOL})
                m = JOB.fullmatch(self.path)
                if not m:
                    raise AgentError(404, "not found")
                record = agent.get(m[1])
                if m[2]:
                    return self._send(200, agent.jobs.log(m[1]).encode(), "text/plain; charset=utf-8")
                self._json(200, record)
            except AgentError as e:
                self._fail(e)

        def log_message(self, format: str, *args: Any) -> None:  # the journal has the audit trail
            pass

    return Handler


class UnixHTTPServer(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True

    def get_request(self) -> tuple[Any, Any]:
        sock, _ = super().get_request()
        return sock, ("local", 0)  # BaseHTTPRequestHandler wants a (host, port) pair


def serve_unix(agent: Agent, path: Path, mode: int = 0o660) -> UnixHTTPServer:
    path.unlink(missing_ok=True)
    server = UnixHTTPServer(str(path), handler_for(agent))
    path.chmod(mode)
    return server


def server_context(cert: Path, key: Path, trusted_client: Path) -> ssl.SSLContext:
    """TLS server side: our certificate, and only the client certificate in TRUSTED_CLIENT."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.load_cert_chain(cert, key)
    ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.load_verify_locations(trusted_client)
    return ctx


class TlsServer(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request: Any, client_address: Any) -> None:
        """A peer that fails the handshake (no client certificate, one we do not pin, a port scan) is
        one line in the journal; a bug in a handler keeps its traceback."""
        exc = sys.exc_info()[1]
        if isinstance(exc, (ssl.SSLError, ConnectionError, TimeoutError)):
            print(f"muelle-agent: refused a connection from {client_address[0]}: {exc}", file=sys.stderr)
        else:
            super().handle_error(request, client_address)


def serve_tls(agent: Agent, host: str, port: int, ctx: ssl.SSLContext) -> ThreadingHTTPServer:
    server = TlsServer((host, port), handler_for(agent))
    server.daemon_threads = True
    # the handshake happens on the first read, in the request's own thread: a slow client cannot stall accept
    server.socket = ctx.wrap_socket(server.socket, server_side=True, do_handshake_on_connect=False)
    return server


def serve_forever(server: socketserver.BaseServer, agent: Agent) -> None:
    try:
        server.serve_forever()
    finally:
        server.server_close()
        agent.shutdown()
