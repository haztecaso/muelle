"""WordPress sites (kind `wordpress`, experimental).

WordPress lives in the site's `root`, owned by its system user `app_name`,
whose MariaDB user authenticates through the unix socket. muelle runs as
another user, so everything that touches the site goes through the site
helper (muelle.helper), which runs the actions below as `app_name`.
"""

import json
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .sites import ActionError, ConfigError, Site, build, usage

MAINTENANCE_MODES = ("off", "dump", "full")


@dataclass(frozen=True, kw_only=True)
class WordPressBackup:
    """The `backup` capability of a WordPress site: maintenance mode, what is left out, where its dump goes.

    `excludes` are paths relative to `root` whose contents are not archived (the directories are).
    """

    maintenance_mode: str
    excludes: tuple[str, ...]
    spool: Path

    @classmethod
    def from_json(cls, data: dict[str, Any], what: str) -> WordPressBackup:
        if data.get("maintenance_mode") not in MAINTENANCE_MODES:
            raise ConfigError(f"{what}: maintenance_mode must be one of {MAINTENANCE_MODES}")
        return build(cls, data, what, excludes=tuple(data.get("excludes", ())), spool=Path(data["spool"]))


@dataclass(frozen=True, kw_only=True)
class WordPressSite(Site):
    """A WordPress site: `root` is its installation, `app_name` its user, pool and database."""

    root: Path
    app_name: str
    backup: WordPressBackup | None = None

    @classmethod
    def typed(cls, data: dict[str, Any]) -> dict[str, Any]:
        typed: dict[str, Any] = {"root": Path(data["root"])} if "root" in data else {}
        if data.get("backup"):
            typed["backup"] = WordPressBackup.from_json(data["backup"], "backup")
        elif "backup" in data:
            typed["backup"] = None
        return typed


# a single wp-cli call; the helper's RuntimeMaxSec bounds the whole request
WP_TIMEOUT = 60
LIST_FIELDS = "--fields=name,status,version,update,update_version"


class WpError(Exception):
    pass


def _run(site: WordPressSite, *args: str) -> subprocess.CompletedProcess[str]:
    exe = shutil.which("wp")
    if exe is None:
        raise WpError("wp-cli not found on PATH")
    # plugins and themes are listed from their files, never loaded: a broken or
    # hostile plugin cannot run in the helper
    cmd = [exe, f"--path={site.root}", "--no-color", "--skip-plugins", "--skip-themes", *args]
    return subprocess.run(cmd, capture_output=True, text=True, timeout=WP_TIMEOUT, check=False)


def wp(site: WordPressSite, *args: str) -> str:
    """The answer of `wp ARGS`: the last line of its stdout. Every command used
    here answers in one line (a value or JSON), and PHP prints its notices (such
    as deprecations raised by wp-cli's phar) on stdout before it: those go to
    stderr, the helper's journal. WpError with the message if it fails."""
    r = _run(site, *args)
    if r.returncode != 0:
        raise WpError((r.stderr or r.stdout).strip()[-500:] or f"wp exited with {r.returncode}")
    lines = [line for line in r.stdout.splitlines() if line.strip()]
    if len(lines) > 1:
        print("\n".join(lines[:-1]), file=sys.stderr)
    return lines[-1] if lines else ""


def _parse_list(out: str) -> list[Any]:
    """wp-cli prints a success line instead of `[]` when there is nothing to list."""
    out = out.strip()
    return json.loads(out) if out.startswith("[") else []


def _section(collect: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    """One part of the inventory: its failure is reported in place, the rest goes on."""
    try:
        return collect()
    except (WpError, OSError, ValueError, subprocess.TimeoutExpired) as e:
        return {"error": str(e)}


def _checksums(site: WordPressSite) -> dict[str, Any]:
    r = _run(site, "core", "verify-checksums")
    return {"ok": r.returncode == 0, "output": (r.stdout + r.stderr).strip()[-2000:]}


def inventory(site: WordPressSite, params: dict[str, Any]) -> dict[str, Any]:
    """Core, plugins and themes with their pending updates, database and disk size, checksums."""
    if params:
        raise ActionError("inventory takes no params")
    return {
        "core": _section(
            lambda: {
                "version": wp(site, "core", "version").strip(),
                "updates": _parse_list(wp(site, "core", "check-update", "--format=json")),
            }
        ),
        "plugins": _section(lambda: {"items": _parse_list(wp(site, "plugin", "list", "--format=json", LIST_FIELDS))}),
        "themes": _section(lambda: {"items": _parse_list(wp(site, "theme", "list", "--format=json", LIST_FIELDS))}),
        "db": _section(lambda: {"bytes": int(wp(site, "db", "size", "--size_format=b").strip())}),
        "disk": _section(lambda: dict(zip(("bytes", "files"), usage(site.root), strict=True))),
        "checksums": _section(lambda: _checksums(site)),
    }


# helper actions of WordPress sites, run as the site's user (muelle.helper)
ACTIONS: dict[str, Callable[[WordPressSite, dict[str, Any]], dict[str, Any]]] = {"inventory": inventory}
