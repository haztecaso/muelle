"""Backup inventory (`muelle backups`): what each destination holds for each site.

Collected by the backup unit, the only process holding the repository
secrets, and cached in `<stateDir>/backups/<site>.json` (plus
`_destinations.json` for repository sizes and orphaned archives, written once per destination).
`muelle backups` only reads the cache. A destination that cannot be read is
reported as `error`, not raised. A site is `stale` when any destination has
no archive or its last one is older than `staleAfterHours`; a failed run
shows in `last_run`, not in `stale` (`muelle backups` exits 1 for both).
Orphans are archives named like muelle's (`<kind>_<site>_<timestamp>`) of a site
that is no longer backed up; they are reported, never pruned or deleted unasked.
"""

import json
import re
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .backup import STAMP, BackupError, archive_glob, run_path
from .config import Config
from .sites import Site
from .state import utc_now, write_json_atomic
from .store import BackupStore, BorgError


def path(config: Config, name: str) -> Path:
    return config.state_dir / "backups" / f"{name}.json"


def read(config: Config, name: str) -> dict[str, Any] | None:
    try:
        return json.loads(path(config, name).read_text())
    except OSError, ValueError:
        return None


def _stamp(archive: str) -> datetime:
    """The UTC time in an archive's name (borg's own `start` has no time zone)."""
    return datetime.strptime(archive.rsplit("_", 1)[1], STAMP).replace(tzinfo=UTC)


def _name_pattern(site: Site) -> re.Pattern[str]:
    """Exactly the names `archive_name` makes for SITE (borg only filters by glob)."""
    return re.compile(rf"{re.escape(site.kind)}_{re.escape(site.name)}_\d{{8}}T\d{{6}}Z")


_ANY_NAME = re.compile(r"(?P<key>[^_]+_[^_]+)_\d{8}T\d{6}Z")


def orphan_glob(key: str) -> str:
    """Matches the archives of orphan KEY (`<kind>_<site>`) only, like `archive_glob` does for a site."""
    return f"{key}_" + "[0-9]" * 8 + "T" + "[0-9]" * 6 + "Z"


def orphans(config: Config, store: BackupStore) -> dict[str, list[str]]:
    """Archives named like muelle's that belong to no site with a backup, by `<kind>_<site>`.

    Names that do not match exactly are not muelle's, and are never reported."""
    known = {f"{s.kind}_{s.name}" for s in config.backed_up.values()}
    found: dict[str, list[str]] = {}
    for a in store.list("*"):
        m = _ANY_NAME.fullmatch(a["name"])
        if m and m["key"] not in known:
            found.setdefault(m["key"], []).append(a["name"])
    return {key: sorted(names) for key, names in sorted(found.items())}


def _destination(config: Config, site: Site, store: BackupStore, now: datetime) -> dict[str, Any]:
    if config.backups is None:
        raise BackupError("no backup destinations configured")
    pattern = _name_pattern(site)
    try:
        archives = sorted(n for a in store.list(archive_glob(site)) if pattern.fullmatch(n := a["name"]))
        if not archives:
            return {"archives": 0, "last": None, "age_seconds": None, "size": None, "stale": True}
        last = archives[-1]
        age = int((now - _stamp(last)).total_seconds())
        stats = store.archive_info(last)["stats"]
        size = {k: stats[f"{k}_size"] for k in ("original", "compressed", "deduplicated")}
        return {
            "archives": len(archives),
            "last": last,
            "age_seconds": age,
            "size": size,
            "stale": age > config.backups.stale_after_hours * 3600,
        }
    except (BorgError, KeyError, ValueError, IndexError) as e:
        return {"error": str(e), "stale": True}


def collect(
    config: Config, name: str, stores: Mapping[str, BackupStore], now: datetime | None = None
) -> dict[str, Any]:
    site = config.sites[name]
    moment = now or datetime.now(UTC)
    destinations = {d: _destination(config, site, s, moment) for d, s in stores.items()}
    try:
        last_run = json.loads(run_path(config, name).read_text())
    except OSError, ValueError:
        last_run = None
    return {
        "site": name,
        "kind": site.kind,
        "generated_at": utc_now(),
        "destinations": destinations,
        "last_run": last_run,
        "stale": any(d["stale"] for d in destinations.values()),
    }


def refresh(
    config: Config, name: str, stores: Mapping[str, BackupStore], now: datetime | None = None
) -> dict[str, Any]:
    out = collect(config, name, stores, now)
    write_json_atomic(path(config, name), out)
    return out


def refresh_all(config: Config, stores: Mapping[str, BackupStore]) -> int:
    """Refreshes every site and the repository sizes; exit status 1 if a destination cannot be read."""
    failed = False
    for name in sorted(config.backed_up):
        out = refresh(config, name, stores)
        failed |= any("error" in d for d in out["destinations"].values())
    repos: dict[str, Any] = {}
    for dest, store in stores.items():
        try:
            stats = store.repo_info()["cache"]["stats"]
            repos[dest] = {"total_size": stats["total_size"], "deduplicated_size": stats["unique_csize"]}
            found = orphans(config, store)
            repos[dest]["orphans"] = {k: {"archives": len(n), "last": n[-1]} for k, n in found.items()}
        except (BorgError, KeyError) as e:
            repos[dest] = {"error": str(e)}
            failed = True
    write_json_atomic(
        config.state_dir / "backups" / "_destinations.json", {"generated_at": utc_now(), "destinations": repos}
    )
    return 1 if failed else 0
