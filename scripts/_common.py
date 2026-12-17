"""Helpers shared by the scripts.

`uv run --script scripts/<name>` puts `scripts/` first on `sys.path`, so the scripts
import this module as `_common`. Each script lists the dependencies it needs, loguru
included, in its own PEP 723 block; this module needs only loguru.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Any

from loguru import logger


class ScriptError(Exception):
    """A user-facing failure: logged without a traceback."""


def configure_logging() -> None:
    """Warnings and errors to stderr with their level; plain messages for the rest."""
    logger.remove()

    def fmt(record: Any) -> str:
        plain = record["level"].no < 30
        return ("{message}\n" if plain else "<level>{level}</level>: {message}\n") + "{exception}"

    def sink(message: Any) -> None:
        # resolved on every message, so redirected or captured stderr works
        sys.stderr.write(str(message))

    logger.add(sink, format=fmt, colorize=sys.stderr.isatty())


def run_git(*args: str, cwd: Path, check: bool = True, error: type[ScriptError] = ScriptError) -> str:
    """Stdout of `git *args`, stripped. A failing command raises `error`, or gives "" with check=False."""
    proc = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        if check:
            raise error(f"git {' '.join(args)}: {(proc.stderr or proc.stdout).strip() or 'failed'}")
        return ""
    return proc.stdout.strip()
