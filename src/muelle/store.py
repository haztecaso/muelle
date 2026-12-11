"""Backup store: the narrow boundary between muelle and the tool holding backups.

`BackupStore` is the port (ADR 0001); `BorgStore` is its only adapter. Archives
are named by the caller and filtered with shell-style globs. `mount` and
`extract` join the port with the restore and preview phases.
"""

import json
import os
import subprocess
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from .backup_config import Retention

type Archives = list[dict[str, Any]]


class BorgError(Exception):
    pass


class BackupStore(Protocol):
    def create(self, name: str, paths: Sequence[Path], excludes: Sequence[str]) -> dict[str, Any]: ...
    def list(self, glob: str) -> Archives: ...
    def archive_info(self, name: str) -> dict[str, Any]: ...
    def repo_info(self) -> dict[str, Any]: ...
    def prune(self, glob: str, retention: Retention) -> None: ...
    def compact(self) -> None: ...
    def delete(self, glob: str) -> None: ...


@dataclass(frozen=True)
class BorgStore:
    """A borg repository REPO. ENV adds to the process environment (BORG_PASSCOMMAND, BORG_RSH, ...)."""

    repo: str
    env: Mapping[str, str] = field(default_factory=dict)
    run: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run

    def _borg(self, *args: str, ok: tuple[int, ...] = (0,), timeout: float | None = None) -> str:
        try:
            r = self.run(
                ["borg", *args],
                capture_output=True,
                text=True,
                env={**os.environ, **self.env},
                timeout=timeout,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as e:
            raise BorgError(str(e)) from e
        if r.returncode not in ok:
            raise BorgError((r.stderr or r.stdout).strip()[-500:] or f"borg exited with {r.returncode}")
        return r.stdout

    def create(self, name: str, paths: Sequence[Path], excludes: Sequence[str]) -> dict[str, Any]:
        """Archives PATHS as NAME. EXCLUDES are complete borg patterns (`fm:path/*`, paths without the leading slash).

        Exit 1 (a file vanished while archiving) is a warning, not a failure."""
        args = ["create", "--json", "--compression", "auto,zstd", *(f"--exclude={e}" for e in excludes)]
        return json.loads(self._borg(*args, f"{self.repo}::{name}", *map(str, paths), ok=(0, 1)))

    def list(self, glob: str) -> Archives:
        return json.loads(self._borg("list", "--json", "-a", glob, self.repo))["archives"]

    def archive_info(self, name: str) -> dict[str, Any]:
        return json.loads(self._borg("info", "--json", f"{self.repo}::{name}"))["archives"][0]

    def repo_info(self) -> dict[str, Any]:
        return json.loads(self._borg("info", "--json", self.repo))

    def prune(self, glob: str, retention: Retention) -> None:
        keep = retention.borg_args()
        if not keep:
            raise BorgError("retention keeps nothing: refusing to prune")
        self._borg("prune", "-a", glob, *keep, self.repo)

    def compact(self) -> None:
        """Frees the space of deleted archives: the costliest operation on a remote, so once per run, not per prune."""
        self._borg("compact", self.repo)

    def delete(self, glob: str) -> None:
        """Deletes every archive matching GLOB (the space is freed by `compact`)."""
        self._borg("delete", "-a", glob, self.repo)
