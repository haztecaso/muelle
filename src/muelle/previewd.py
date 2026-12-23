"""The privileged half of backup previews: `muelle-preview-helper`, one request per connection.

Starting a preview mounts an archive (as the backup identity), mounts an
overlay, and starts services as other users; the agent (an unprivileged
service that speaks HTTP to other hosts) must not be able to do any of that
beyond this list. Like the site helper, systemd starts this process per
connection (`Accept=yes`) as root, with a socket only the muelle group reaches:

    request:  {"action": "up|down|extend|list|sweep", "params": {...}}
    response: {"ok": true, "result": {...}} | {"ok": false, "error": "..."}

`up` takes the parameters of `preview.Params`, so nothing a caller sends ends
up in a command line: units are static templates that read the files this
process writes (`params.json`, owned by root).
"""

import grp
import json
import os
import pwd
import re
import shutil
import socket
import subprocess
import sys
import time
import traceback
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import IO, Any, Protocol

from . import preview
from .config import Config
from .preview import LABEL, Layout, Params, Record
from .preview_config import PreviewConfig
from .sites import ActionError

MAX_REQUEST = 16 * 1024
SERVE_TIMEOUT = 20.0
START_TIMEOUT = 600
STORE_USER = "muelle-backup"
CLIENT_TIMEOUT = START_TIMEOUT + 60


class Host(Protocol):
    """What the helper does to the machine; a fake in the tests."""

    def systemctl(self, *args: str, timeout: float = 60) -> subprocess.CompletedProcess[str]: ...
    def prepare(self, layout: Layout, user: str, group: str) -> None: ...
    def mounted(self, path: Path) -> bool: ...
    def umount(self, path: Path) -> None: ...
    def diagnose(self, layout: Layout) -> str: ...
    def active_labels(self) -> set[str]: ...
    def wait_serving(self, layout: Layout, timeout: float) -> bool: ...


class SystemHost:
    def systemctl(self, *args: str, timeout: float = 60) -> subprocess.CompletedProcess[str]:
        cmd = ["systemctl", *args]
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)

    def prepare(self, layout: Layout, user: str, group: str) -> None:
        """Creates the directories of a preview with the owners its units need."""
        uid, gid = pwd.getpwnam(user).pw_uid, grp.getgrnam(group).gr_gid
        store = pwd.getpwnam(STORE_USER).pw_uid
        for path, owner, mode in (
            (layout.scratch, (0, 0), 0o755),
            (layout.mnt, (store, 0), 0o755),
            (layout.merged, (0, 0), 0o755),
            (layout.upper, (0, 0), 0o755),
            (layout.work, (0, 0), 0o755),
            (layout.db, (uid, gid), 0o750),
            # others may traverse (the mount step runs as the backup user and reads params.json)
            (layout.run, (uid, gid), 0o751),
            (layout.run / "t", (uid, gid), 0o750),
        ):
            path.mkdir(parents=True, exist_ok=True)
            os.chown(path, *owner)
            path.chmod(mode)

    def wait_serving(self, layout: Layout, timeout: float) -> bool:
        """Waits for the web server's socket: its unit is started before nginx has created it."""
        deadline = time.monotonic() + timeout
        while not layout.web_socket.exists():
            if time.monotonic() > deadline:
                return False
            time.sleep(0.1)
        return True

    def mounted(self, path: Path) -> bool:
        target = str(path.resolve())
        try:
            for line in Path("/proc/self/mountinfo").read_text().splitlines():
                if line.split()[4].replace("\\040", " ") == target:
                    return True
        except OSError:
            return False
        return False

    def umount(self, path: Path) -> None:
        subprocess.run(["umount", "-l", str(path)], check=False, capture_output=True)  # noqa: S607

    def _tail(self, unit: str, lines: int = 8) -> str:
        r = subprocess.run(
            ["journalctl", "--no-pager", "-o", "cat", "-n", str(lines), "-u", unit],  # noqa: S607
            capture_output=True,
            text=True,
            check=False,
        )
        return r.stdout.strip()

    def diagnose(self, layout: Layout) -> str:
        """Why a start failed: the first unit that failed, in start order, and its own last lines.
        The units after it fail only because they depend on it, and systemctl's message for that
        ("A dependency job failed") names none of them. With nothing failed, the web side's lines."""
        listed = self.systemctl("list-units", "--plain", "--no-legend", "--all", "--state=failed", *layout.units)
        failed = [u for u in reversed(layout.units) if u in listed.stdout]
        if not failed:
            return "\n".join(self._tail(u) for u in (layout.units[0], layout.units[1])).strip()
        also = f"\n(then failed: {', '.join(u.split('@')[0] for u in failed[1:])})" if failed[1:] else ""
        return f"{failed[0]} failed:\n{self._tail(failed[0])}{also}"

    def active_labels(self) -> set[str]:
        r = self.systemctl("list-units", "--plain", "--no-legend", "--all", "muelle-preview@*.target")
        return {
            m[1] for line in r.stdout.splitlines() if (m := re.match(r"muelle-preview@(\S+)\.target\s", line.strip()))
        }


class Previewd:
    def __init__(
        self,
        config: PreviewConfig,
        destinations: set[str],
        host: Host,
        clock: Callable[[], datetime] = preview.now,
    ) -> None:
        self.cfg, self.destinations, self.host, self.clock = config, destinations, host, clock

    def _layout(self, label: object) -> Layout:
        if not isinstance(label, str) or not LABEL.fullmatch(label):
            raise ActionError(f"invalid preview label {label!r}")
        return Layout(self.cfg, label)

    def _records(self) -> list[Record]:
        found = (preview.read_record(p) for p in sorted((self.cfg.scratch_dir / "records").glob("*.json")))
        return [r for r in found if r is not None]

    # -- actions ---------------------------------------------------------

    def up(self, raw: dict[str, Any]) -> dict[str, Any]:
        params = Params.validate(raw, self.cfg, self.destinations)
        layout = Layout(self.cfg, params.label)
        if (existing := preview.read_record(layout.record)) is not None:
            if existing.archive != params.archive:  # two archives with the same short hash
                raise ActionError(f"preview {existing.label} is of another archive: stop it first")
            if existing.state != "ready":
                raise ActionError(f"preview {existing.label} is {existing.state}")
            return existing.view(self.clock()) | {"existing": True}
        if len(self._records()) >= self.cfg.max_previews:
            raise ActionError(f"{self.cfg.max_previews} previews are running: stop one first")
        record = preview.new_record(params, "starting", self.clock())
        preview.write_record(layout, record)
        try:
            self.host.prepare(layout, self.cfg.user, self.cfg.web_group)
            layout.params.write_text(json.dumps({"label": params.label, **_params_json(params)}))
            layout.params.chmod(0o644)
            layout.status.write_text(preview.status_json(record))
            layout.status.chmod(0o644)
            started = self.host.systemctl("start", layout.target, timeout=START_TIMEOUT)
            if started.returncode:
                why = self.host.diagnose(layout) or started.stderr.strip()[-300:]
                raise ActionError(f"preview {params.label} did not start: {why}")
            if not self.host.wait_serving(layout, SERVE_TIMEOUT):
                raise ActionError(
                    f"preview {params.label} started but its web server did not listen\n{self.host.diagnose(layout)}"
                )
        except BaseException:
            self.down(params.label)
            raise
        record = replace(record, state="ready")
        preview.write_record(layout, record)
        return record.view(self.clock()) | {"existing": False}

    def down(self, label: object) -> dict[str, Any]:
        layout = self._layout(label)
        existed = layout.record.exists() or layout.scratch.exists() or layout.run.exists()
        # one call, so that it waits for every unit: the directories go only after they stopped
        self.host.systemctl("stop", *layout.units, layout.target, timeout=120)
        # a preview that failed to start leaves its units failed: nothing of it should remain
        self.host.systemctl("reset-failed", *layout.units, layout.target, timeout=30)
        # the mounts of a unit that failed to stop cleanly: never delete through them
        for mount in (layout.merged, layout.mnt):
            if self.host.mounted(mount):
                self.host.umount(mount)
        for sub in (layout.upper, layout.work, layout.db):
            shutil.rmtree(sub, ignore_errors=True)
        for sub in (layout.merged, layout.mnt):
            try:
                sub.rmdir()
            except FileNotFoundError:
                pass
            except OSError as e:
                raise ActionError(f"{sub} is still in use, not removing {layout.scratch}: {e}") from e
        shutil.rmtree(layout.scratch, ignore_errors=True)
        shutil.rmtree(layout.run, ignore_errors=True)
        layout.record.unlink(missing_ok=True)
        return {"label": layout.label, "stopped": existed}

    def extend(self, label: object, seconds: object) -> dict[str, Any]:
        layout = self._layout(label)
        record = preview.read_record(layout.record)
        if record is None or record.state != "ready":
            raise ActionError(f"no running preview {layout.label}")
        if (
            isinstance(seconds, bool)
            or not isinstance(seconds, int)
            or not preview.MIN_TTL <= seconds <= self.cfg.max_ttl
        ):
            raise ActionError(f"seconds must be between {preview.MIN_TTL} and {self.cfg.max_ttl}")
        record = replace(record, expires=(self.clock() + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%SZ"))
        preview.write_record(layout, record)
        layout.status.write_text(preview.status_json(record))
        return record.view(self.clock())

    def listing(self) -> dict[str, Any]:
        now = self.clock()
        return {"previews": [r.view(now) for r in self._records()]}

    def sweep(self) -> dict[str, Any]:
        """Stops expired previews and removes what no record accounts for (a crash, a failed start)."""
        now, removed = self.clock(), []
        known = {r.label: r for r in self._records()}
        for label, record in known.items():
            if record.view(now)["expired"]:
                self.down(label)
                removed.append(label)
        orphans = {p.name for d in (self.cfg.scratch_dir, self.cfg.run_dir) for p in d.iterdir() if p.is_dir()}
        for label in sorted((orphans | self.host.active_labels()) - set(known)):
            if LABEL.fullmatch(label):
                self.down(label)
                removed.append(label)
        return {"removed": removed}


def _params_json(params: Params) -> dict[str, Any]:
    return {
        "site": params.site, "archive": params.archive, "destination": params.destination,
        "root": str(params.root), "dump_dir": str(params.dump_dir), "public_host": params.public_host,
        "origin_host": params.origin_host,
    }  # fmt: skip


def handle(daemon: Previewd, req: object) -> dict[str, Any]:
    if not isinstance(req, dict) or req.keys() - {"action", "params"}:
        raise ActionError("request must be an object with action and params")
    action, params = req.get("action"), req.get("params", {})
    if not isinstance(params, dict):
        raise ActionError("params must be an object")
    match action:
        case "up":
            return daemon.up(params)
        case "down":
            return daemon.down(params.get("label"))
        case "extend":
            return daemon.extend(params.get("label"), params.get("seconds"))
        case "list":
            return daemon.listing()
        case "sweep":
            return daemon.sweep()
    raise ActionError(f"unknown action {action!r}")


def serve(daemon: Previewd, inp: IO[bytes], out: IO[bytes]) -> int:
    def reply(response: dict[str, Any]) -> None:
        out.write(json.dumps(response).encode() + b"\n")
        out.flush()

    try:
        line = inp.readline(MAX_REQUEST + 1)
        if len(line) > MAX_REQUEST:
            raise ActionError("request too large")
        try:
            req = json.loads(line)
        except ValueError:
            raise ActionError("invalid JSON") from None
        result = handle(daemon, req)
    except ActionError as e:
        # refused, and the client was told why: not a failure of the helper's unit
        print(f"refused: {e}", file=sys.stderr)
        reply({"ok": False, "error": str(e)})
        return 0
    except Exception:
        traceback.print_exc(file=sys.stderr)
        reply({"ok": False, "error": "internal error"})
        return 1
    reply({"ok": True, "result": result})
    return 0


def request(path: Path, action: str, params: dict[str, Any] | None = None, timeout: float = CLIENT_TIMEOUT) -> Any:
    """Asks the helper at PATH; the result, or ActionError with the helper's message."""
    body = json.dumps({"action": action, "params": params or {}}).encode() + b"\n"
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(timeout)
            s.connect(str(path))
            s.sendall(body)
            s.shutdown(socket.SHUT_WR)
            with s.makefile("rb") as f:
                line = f.readline()
    except OSError as e:
        raise ActionError(f"cannot reach the preview helper: {e}") from e
    if not line:
        raise ActionError("the preview helper closed the connection without answering")
    response = json.loads(line)
    if not response.get("ok"):
        raise ActionError(response.get("error", "failed"))
    return response["result"]


def main() -> int:
    config = Config.load()
    if config.previews is None:
        raise SystemExit("muelle-preview-helper: previews are not enabled on this host")
    destinations = set(config.backups.destinations) if config.backups else set()
    return serve(Previewd(config.previews, destinations, SystemHost()), sys.stdin.buffer, sys.stdout.buffer)


def sweep_main() -> int:
    """`muelle-preview-sweep`: what the timer runs, as root, without a socket."""
    config = Config.load()
    if config.previews is None:
        return 0
    removed = Previewd(config.previews, set(), SystemHost()).sweep()["removed"]
    for label in removed:
        print(f"removed preview {label}", file=sys.stderr)
    return 0
