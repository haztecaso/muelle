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
    def mount_command(
        self, name: str, mountpoint: Path, owner: tuple[int, int] | None = None
    ) -> tuple[Sequence[str], Mapping[str, str]]: ...
    def extract(self, name: str, dest: Path, paths: Sequence[str] = ()) -> None: ...


@dataclass(frozen=True)
class BorgStore:
    """A borg repository REPO. ENV adds to the process environment (BORG_PASSCOMMAND, BORG_RSH, ...)."""

    repo: str
    env: Mapping[str, str] = field(default_factory=dict)
    run: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run

    def _borg(
        self, *args: str, ok: tuple[int, ...] = (0,), timeout: float | None = None, cwd: Path | None = None
    ) -> str:
        try:
            r = self.run(
                ["borg", *args],
                capture_output=True,
                text=True,
                env={**os.environ, **self.env},
                timeout=timeout,
                cwd=cwd,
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

    def mount_command(
        self, name: str, mountpoint: Path, owner: tuple[int, int] | None = None
    ) -> tuple[Sequence[str], Mapping[str, str]]:
        """The command, and the environment to add to the process's, that serve archive NAME read-only
        at MOUNTPOINT until killed (foreground, for a service manager to supervise).

        OWNER is a (uid, gid) that owns every file (both must exist as users and groups): the
        archive keeps the site's own ids, which nobody else on this host has.

        `--bypass-lock`: a mounted archive holds a shared repository lock for as long as it is
        mounted, which would make every scheduled `create`, `prune` and `compact` fail. Without
        the lock a concurrent prune that deletes this very archive turns its reads into I/O errors."""
        options = "allow_other" + (f",uid={owner[0]},gid={owner[1]}" if owner else "")
        cmd = ["borg", "--bypass-lock", "mount", "-f", "-o", options, f"{self.repo}::{name}", str(mountpoint)]
        return cmd, self.env

    def extract(self, name: str, dest: Path, paths: Sequence[str] = ()) -> None:
        """Extracts PATHS (all, if none; paths as in the archive, without the leading slash) into DEST."""
        self._borg("extract", f"{self.repo}::{name}", *paths, cwd=dest)
