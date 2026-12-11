"""Job records of an executor (ADR 0002: a *record*, written by the agent that runs the job).

A job is one action of a fixed list, with validated parameters, never a command
line. Its record is `<dir>/<id>.json`, its output `<dir>/<id>.log`:

    {"id": ..., "action": ..., "params": {...}, "state": "queued|running|succeeded|failed",
     "created": ..., "started": ..., "finished": ..., "result": {...}, "error": null}

Ids are chosen by the submitter and created with `O_EXCL`, so an id is used
once: a replayed submission finds the record and is refused.
"""

import json
import os
import re
from pathlib import Path
from typing import Any, Literal

from .state import utc_now, write_json_atomic

type JobState = Literal["queued", "running", "succeeded", "failed"]

ID = re.compile(r"[a-z0-9][a-z0-9-]{7,63}")


class JobError(Exception):
    pass


class JobExists(JobError):
    pass


class JobNotFound(JobError):
    pass


def check_id(id: str) -> str:
    if not ID.fullmatch(id):
        raise JobError(f"invalid job id {id!r}")
    return id


class JobStore:
    def __init__(self, root: Path) -> None:
        self.root = root

    def path(self, id: str) -> Path:
        return self.root / f"{check_id(id)}.json"

    def log_path(self, id: str) -> Path:
        return self.root / f"{check_id(id)}.log"

    def create(self, id: str, action: str, params: dict[str, Any]) -> dict[str, Any]:
        """Records a queued job; JobExists if the id was used before."""
        record = {
            "id": id,
            "action": action,
            "params": params,
            "state": "queued",
            "created": utc_now(),
            "started": None,
            "finished": None,
            "result": None,
            "error": None,
        }
        try:
            fd = os.open(self.path(id), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o640)
        except FileExistsError:
            raise JobExists(f"job {id} already exists") from None
        with os.fdopen(fd, "w") as f:
            f.write(json.dumps(record, indent=2) + "\n")
        return record

    def get(self, id: str) -> dict[str, Any]:
        try:
            return json.loads(self.path(id).read_text())
        except FileNotFoundError:
            raise JobNotFound(f"no job {id}") from None
        except ValueError as e:
            raise JobError(f"unreadable record of job {id}") from e

    def update(self, id: str, **fields: Any) -> dict[str, Any]:
        record = self.get(id) | fields
        write_json_atomic(self.path(id), record)
        return record

    def start(self, id: str) -> None:
        self.update(id, state="running", started=utc_now())

    def finish(self, id: str, result: dict[str, Any] | None, error: str | None) -> None:
        self.update(
            id,
            state="failed" if error else "succeeded",
            finished=utc_now(),
            result=result,
            error=error,
        )

    def log(self, id: str) -> str:
        try:
            return self.log_path(id).read_text(errors="replace")
        except FileNotFoundError:
            return ""

    def append_log(self, id: str, line: str) -> None:
        with self.log_path(id).open("a") as f:
            f.write(f"{utc_now()} {line}\n")

    def unfinished(self) -> list[str]:
        out = []
        for path in sorted(self.root.glob("*.json")):
            try:
                if json.loads(path.read_text()).get("state") in ("queued", "running"):
                    out.append(path.stem)
            except OSError, ValueError:
                continue
        return out
