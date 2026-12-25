"""Site helper: actions that must run as a site's own user.

systemd starts `muelle-site-helper <site>` once per connection to the site's
socket (`Accept=yes`), as the site's user, with the connection on stdin and
stdout. The process reads one JSON request line, runs one action of the
site's kind (a whitelist, `ACTIONS`) within its budget (`budget`: `siteHelper.timeoutSec`, or
`dumpTimeoutSec` for the dump) and writes one JSON response line. Who
may connect is decided by the socket's permissions: the muelle group.

    request:  {"action": "<name>", "params": {...}}   (params optional)
    response: {"ok": true, "result": {...}} | {"ok": false, "error": "..."}

`request` is the client side, used by muelle's own processes.
"""

import json
import os
import pwd
import signal
import socket
import sys
import threading
import traceback
from collections.abc import Callable, Mapping
from typing import IO, Any

from . import wordpress
from .config import Config
from .sites import ActionError, Site

type Action = Callable[[Any, dict[str, Any]], dict[str, Any]]

# kind -> action name -> action(site, params)
ACTIONS: dict[str, Mapping[str, Action]] = {"wordpress": wordpress.ACTIONS}
MAX_REQUEST = 64 * 1024
# for the actions that are not a dump; above any siteHelper.timeoutSec in practice: the helper answers first
CLIENT_TIMEOUT = 900


class HelperError(Exception):
    pass


def budget(action: str, config: Config) -> int:
    """Seconds ACTION may run: the dump has its own limit, every other action the general one."""
    limits = config.site_helper
    return limits.dump_timeout_sec if action == "dump" else limits.timeout_sec


def _expire(budget: int) -> Callable[[int, Any], None]:
    def handler(signum: int, frame: Any) -> None:
        raise ActionError(f"timed out after {budget} s")

    return handler


def _run_within(budget: int, action: Action, site: Site, params: dict[str, Any]) -> dict[str, Any]:
    """Runs ACTION for at most BUDGET seconds: the alarm raises inside it, so its `finally` blocks run.

    systemd's `RuntimeMaxSec` stays as the backstop that kills a request that ignores the alarm.
    Signals only reach the main thread: the helper process serves from it; a caller in another
    thread (a test serving over a socket) runs the action without a budget."""
    if threading.current_thread() is not threading.main_thread():
        return action(site, params)
    previous = signal.signal(signal.SIGALRM, _expire(budget))
    signal.alarm(budget)
    try:
        return action(site, params)
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)


def parse_request(line: bytes, kind: str) -> tuple[str, dict[str, Any]]:
    if len(line) > MAX_REQUEST:
        raise HelperError("request too large")
    try:
        req = json.loads(line)
    except ValueError:
        raise HelperError("invalid JSON") from None
    if not isinstance(req, dict):
        raise HelperError("request must be an object")
    if extra := req.keys() - {"action", "params"}:
        raise HelperError(f"unknown keys {sorted(extra)}")
    action, params = req.get("action"), req.get("params", {})
    if not isinstance(action, str) or action not in ACTIONS.get(kind, {}):
        raise HelperError(f"unknown action {action!r}")
    if not isinstance(params, dict):
        raise HelperError("params must be an object")
    return action, params


def serve(config: Config, name: str, inp: IO[bytes], out: IO[bytes], user: str | None = None) -> int:
    """Answers one request read from INP on OUT, for site NAME; USER defaults to the process's."""

    def reply(response: dict[str, Any]) -> None:
        out.write(json.dumps(response).encode() + b"\n")
        out.flush()

    try:
        site = config.sites.get(name)
        if site is None or site.helper is None:
            raise HelperError(f"no helper for site {name!r}")
        user = user or pwd.getpwuid(os.getuid()).pw_name
        if user != site.helper.user:
            raise HelperError(f"running as {user}, not {site.helper.user}")
        action, params = parse_request(inp.readline(MAX_REQUEST + 1), site.kind)
        result = _run_within(budget(action, config), ACTIONS[site.kind][action], site, params)
    except (HelperError, ActionError) as e:
        reply({"ok": False, "error": str(e)})
        return 1
    except Exception:
        # details go to the journal, not to the caller
        traceback.print_exc(file=sys.stderr)
        reply({"ok": False, "error": "internal error"})
        return 1
    reply({"ok": True, "result": result})
    return 0


def request(site: Site, action: str, params: dict[str, Any] | None = None, timeout: float = CLIENT_TIMEOUT) -> Any:
    """Runs ACTION through SITE's helper; returns its result or raises HelperError."""
    if site.helper is None:
        raise HelperError(f"site {site.name} has no helper")
    body = json.dumps({"action": action, "params": params or {}}).encode() + b"\n"
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(timeout)
            s.connect(str(site.helper.socket))
            s.sendall(body)
            s.shutdown(socket.SHUT_WR)
            with s.makefile("rb") as f:
                line = f.readline()
    except OSError as e:
        raise HelperError(f"cannot reach the helper of {site.name}: {e}") from e
    if not line:
        raise HelperError(
            f"the helper of {site.name} closed the connection without answering"
            f" (timed out or crashed: journalctl -u 'muelle-site-{site.name}@*')"
        )
    try:
        response = json.loads(line)
    except ValueError:
        raise HelperError(f"invalid response from the helper of {site.name}") from None
    if not response.get("ok"):
        raise HelperError(f"{site.name}: {response.get('error', 'failed')}")
    return response["result"]


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("usage: muelle-site-helper <site>")
    return serve(Config.load(), sys.argv[1], sys.stdin.buffer, sys.stdout.buffer)
