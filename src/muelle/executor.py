"""Executors: where an action runs, from the point of view of whoever asks (ADR 0003).

An executor takes `submit(action, params)`, returns a job id and answers for it
(`get`, `log`). Three transports reach an agent (muelle.agent):

- `LocalExecutor`: the agent in this process (tests, one-shot commands);
- `HttpExecutor` over a unix socket: the agent of this host, a daemon;
- `HttpExecutor` over mutual TLS: the agent of another host.

Nothing here knows host names or networks: an address, a socket or certificate
paths come from the operator's options.
"""

import http.client
import json
import secrets
import socket
import ssl
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol

from .agent import Agent, AgentError
from .config import Config
from .jobs import check_id


class ExecutorError(Exception):
    pass


def split_address(address: str) -> tuple[str, int]:
    host, _, port = address.rpartition(":")
    if not host or not port.isdigit():
        raise ExecutorError(f"address must be <host>:<port>, not {address!r}")
    return host.strip("[]"), int(port)


class Executor(Protocol):
    def submit(self, action: str, params: dict[str, Any]) -> str: ...
    def get(self, id: str) -> dict[str, Any]: ...
    def log(self, id: str) -> str: ...


def new_id() -> str:
    return secrets.token_hex(8)


class LocalExecutor:
    """The agent of this process."""

    def __init__(self, agent: Agent) -> None:
        self.agent = agent

    def submit(self, action: str, params: dict[str, Any]) -> str:
        id = new_id()
        try:
            self.agent.submit({"id": id, "ts": self.agent.clock(), "action": action, "params": params})
        except AgentError as e:
            raise ExecutorError(str(e)) from None
        return id

    def get(self, id: str) -> dict[str, Any]:
        try:
            return self.agent.get(id)
        except AgentError as e:
            raise ExecutorError(str(e)) from None

    def log(self, id: str) -> str:
        self.get(id)
        return self.agent.jobs.log(id)


class _UnixConnection(http.client.HTTPConnection):
    def __init__(self, path: str, timeout: float) -> None:
        super().__init__("localhost", timeout=timeout)
        self._path = path

    def connect(self) -> None:
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self._path)


def client_context(cert: Path, key: Path, trusted_server: Path) -> ssl.SSLContext:
    """TLS client side: our certificate, and only the server certificate in TRUSTED_SERVER."""
    ctx = ssl.create_default_context(cafile=str(trusted_server))
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.load_cert_chain(cert, key)
    return ctx


class HttpExecutor:
    """An agent reached through CONNECT, which makes a fresh connection per request."""

    def __init__(
        self, connect: Callable[[], http.client.HTTPConnection], clock: Callable[[], float] = time.time
    ) -> None:
        self._connect, self._clock = connect, clock

    @classmethod
    def unix(cls, path: Path, timeout: float = 30) -> HttpExecutor:
        return cls(lambda: _UnixConnection(str(path), timeout))

    @classmethod
    def tls(cls, address: str, ctx: ssl.SSLContext, timeout: float = 30) -> HttpExecutor:
        host, port = split_address(address)
        return cls(lambda: http.client.HTTPSConnection(host, port, context=ctx, timeout=timeout))

    @classmethod
    def plain(cls, address: str, timeout: float = 30) -> HttpExecutor:
        """Plain HTTP: only where the network already authenticates and encrypts."""
        host, port = split_address(address)
        return cls(lambda: http.client.HTTPConnection(host, port, timeout=timeout))

    def _call(self, method: str, path: str, body: object = None) -> tuple[int, bytes]:
        conn = self._connect()
        try:
            conn.request(
                method,
                path,
                None if body is None else json.dumps(body),
                {"Content-Type": "application/json"} if body is not None else {},
            )
            r = conn.getresponse()
            return r.status, r.read()
        except (OSError, http.client.HTTPException) as e:
            raise ExecutorError(f"cannot reach the agent: {e}") from e
        finally:
            conn.close()

    def _ok(self, status: int, data: bytes, want: int) -> bytes:
        if status != want:
            try:
                message = json.loads(data).get("error", "failed")
            except ValueError, AttributeError:
                message = "failed"
            raise ExecutorError(f"agent answered {status}: {message}")
        return data

    def submit(self, action: str, params: dict[str, Any]) -> str:
        id = new_id()
        status, data = self._call("POST", "/jobs", {"id": id, "ts": self._clock(), "action": action, "params": params})
        self._ok(status, data, 202)
        return id

    def get(self, id: str) -> dict[str, Any]:
        status, data = self._call("GET", f"/jobs/{check_id(id)}")
        return json.loads(self._ok(status, data, 200))

    def log(self, id: str) -> str:
        status, data = self._call("GET", f"/jobs/{check_id(id)}/log")
        return self._ok(status, data, 200).decode(errors="replace")


def wait(executor: Executor, id: str, timeout: float = 600, interval: float = 1.0) -> dict[str, Any]:
    """Polls job ID until it finishes; the record, or ExecutorError after TIMEOUT seconds."""
    deadline = time.monotonic() + timeout
    while True:
        record = executor.get(id)
        if record["state"] in ("succeeded", "failed"):
            return record
        if time.monotonic() >= deadline:
            raise ExecutorError(f"job {id} still {record['state']} after {timeout:.0f}s")
        time.sleep(interval)


def make_executor(config: Config, name: str) -> Executor:
    """The executor NAME of the config."""
    ex = config.executors.get(name)
    if ex is None:
        raise ExecutorError(f"unknown executor {name!r} (known: {', '.join(config.executors) or 'none'})")
    if ex.socket:
        return HttpExecutor.unix(ex.socket)
    if ex.address is None:
        raise ExecutorError(f"executor {name!r} has neither a socket nor an address")
    if ex.insecure:
        return HttpExecutor.plain(ex.address)
    if not (ex.cert and ex.key and ex.server_cert):
        raise ExecutorError(f"executor {name!r} lacks its certificates")
    return HttpExecutor.tls(ex.address, client_context(ex.cert, ex.key, ex.server_cert))
