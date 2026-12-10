"""Database dump: the one step of a backup that talks to the database.

Kept apart from WordPress on purpose (ADR 0001, stack components): a kind
whose database is MariaDB calls `mysql_dump` with its database name, from a
process running as the database user (MariaDB authenticates by unix socket).
"""

import os
import shutil
import subprocess
from pathlib import Path


class DumpError(Exception):
    pass


def mysql_dump(database: str, dest: Path, timeout: int = 3600) -> int:
    """Writes a consistent dump of DATABASE to DEST (atomically, mode 0600); returns its size in bytes."""
    exe = shutil.which("mariadb-dump") or shutil.which("mysqldump")
    if exe is None:
        raise DumpError("mariadb-dump not found on PATH")
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".tmp")
    cmd = [exe, "--single-transaction", "--quick", "--no-tablespaces", database]
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "wb") as out:
            r = subprocess.run(cmd, stdout=out, stderr=subprocess.PIPE, timeout=timeout, check=False)
        if r.returncode != 0:
            raise DumpError(r.stderr.decode(errors="replace").strip()[-500:] or f"dump exited with {r.returncode}")
        tmp.replace(dest)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise DumpError(str(e)) from e
    finally:
        tmp.unlink(missing_ok=True)
    return dest.stat().st_size
