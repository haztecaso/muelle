"""Site backups: one archive per site holding its files and database dump, in every destination.

`muelle-backup run [site]` (muelle-backup.service, daily; `muelle-backup@<site>.service` for one site)
walks the sites in series. A failure of one site or destination is recorded and
the run goes on. Per site: the helper (as the site's user) switches maintenance
mode and dumps the database into the site's spool; `BackupStore.create` archives
the site's root and the dump; host-side destinations are pruned; the result is
written to `<stateDir>/backups/<site>.run.json`. A lock per destination, taken
before maintenance mode, keeps concurrent runs from waiting on each other in it.
"""

import fcntl
from collections.abc import Generator, Iterable
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from .sites import Site

STAMP = "%Y%m%dT%H%M%SZ"


class BackupError(Exception):
    pass


def archive_name(site: Site, now: datetime) -> str:
    return f"{site.kind}_{site.name}_{now.strftime(STAMP)}"


def archive_glob(site: Site) -> str:
    """Matches the archives of SITE only: site names contain hyphens, so the stamp is spelled out."""
    return f"{site.kind}_{site.name}_" + "[0-9]" * 8 + "T" + "[0-9]" * 6 + "Z"


def exclude_patterns(root: Path, relative: Iterable[str]) -> list[str]:
    """borg `sh:` patterns (no leading slash) excluding the contents of each directory under ROOT."""
    base = root.as_posix().lstrip("/")
    return [f"{base}/{rel.strip('/')}/**" for rel in relative]


@contextmanager
def locked(state_dir: Path, names: Iterable[str]) -> Generator[None]:
    """Holds an exclusive lock per name (sorted, so two runs cannot deadlock) until the block ends."""
    directory = state_dir / "backups" / "locks"
    directory.mkdir(parents=True, exist_ok=True)
    held = []
    try:
        for name in sorted(names):
            f = (directory / f"{name}.lock").open("a")
            held.append(f)
            fcntl.flock(f, fcntl.LOCK_EX)
        yield
    finally:
        for f in held:
            f.close()
