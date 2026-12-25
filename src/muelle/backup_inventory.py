"""Backup inventory (`muelle backups`): what each destination holds for each site.

Collected by the backup units, the only processes holding the repository
secrets, and cached (see `muelle.cache`): per site in `<stateDir>/backups/inventory/<site>.json`,
per destination in `<stateDir>/backups/repositories/<destination>.json` (repository size) and
`<stateDir>/backups/orphans/<destination>.json` (orphaned archives): two caches, so that one
failing does not hold the other back. `muelle backups` only reads them. The cache stores facts (the time of each
site's last archive); `age_seconds` and `stale` are computed when reading, so they are never older
than the read. A site is `stale` when any destination has no archive or its last one is older than
`staleAfterHours`, or when its inventory is missing or older than `MAX_AGE`: unknown is not good.
A destination that cannot be read is reported as `error`, not raised, next to the facts of its last
good read (stale, with their age): an unreachable repository does not erase what was known. A failed run shows in
`last_run` (read from the run record, not copied), not in `stale` (`muelle backups` exits 1 for both).
Orphans are archives named like muelle's (`<kind>_<site>_<timestamp>`) of a site
that is no longer backed up; they are reported, never pruned or deleted unasked.
"""

import json
import re
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import Any

from .backup import STAMP, BackupError, archive_glob, run_path
from .cache import Cache, Clock, Entry, Spec, format_time, parse_time, utcnow
from .config import Config
from .sites import Site
from .store import BackupStore, BorgError

# a day for the timer plus slack: past this the inventory is unknown, not good
MAX_AGE = timedelta(hours=26)
INVENTORY = Spec("backups/inventory", MAX_AGE, "muelle-backup", lock_dir="backups/locks")
REPOSITORIES = Spec("backups/repositories", MAX_AGE, "muelle-backup", lock_dir="backups/locks")
ORPHANS = Spec("backups/orphans", MAX_AGE, "muelle-backup", lock_dir="backups/locks")


def inventory_cache(config: Config) -> Cache[dict[str, Any]]:
    return Cache(config, INVENTORY)


def repositories_cache(config: Config) -> Cache[dict[str, Any]]:
    return Cache(config, REPOSITORIES)


def orphans_cache(config: Config) -> Cache[dict[str, Any]]:
    return Cache(config, ORPHANS)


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


def _destination(site: Site, store: BackupStore) -> dict[str, Any]:
    """The facts about SITE's archives in STORE; the clock-dependent fields are `_aged`'s."""
    pattern = _name_pattern(site)
    try:
        archives = sorted(n for a in store.list(archive_glob(site)) if pattern.fullmatch(n := a["name"]))
        if not archives:
            return {"archives": 0, "last": None, "last_time": None, "size": None}
        last = archives[-1]
        stats = store.archive_info(last)["stats"]
        size = {k: stats[f"{k}_size"] for k in ("original", "compressed", "deduplicated")}
        return {
            "archives": len(archives),
            "last": last,
            "last_time": format_time(_stamp(last)),
            "size": size,
        }
    except (BorgError, KeyError, ValueError, IndexError) as e:
        return {"error": str(e)}


def collect(
    config: Config, name: str, stores: Mapping[str, BackupStore], previous: dict[str, Any] | None = None
) -> dict[str, Any]:
    """The inventory of site NAME; a destination that cannot be read keeps its facts from PREVIOUS."""
    site = config.sites[name]
    before = (previous or {}).get("destinations", {})
    destinations: dict[str, Any] = {}
    for dest, store in stores.items():
        info = _destination(site, store)
        if "error" in info:
            info = {**{k: v for k, v in before.get(dest, {}).items() if k != "error"}, "error": info["error"]}
        destinations[dest] = info
    return {"site": name, "kind": site.kind, "destinations": destinations}


def refresh(
    config: Config, name: str, stores: Mapping[str, BackupStore], clock: Clock = utcnow
) -> Entry[dict[str, Any]]:
    cache = inventory_cache(config)
    # the previous value is read when COLLECT runs, under the lock of the key
    return cache.refresh(name, lambda: collect(config, name, stores, cache.read(name).value), clock)


def _sizes(store: BackupStore) -> dict[str, Any]:
    stats = store.repo_info()["cache"]["stats"]
    return {"total_size": stats["total_size"], "deduplicated_size": stats["unique_csize"]}


def _orphans(config: Config, store: BackupStore) -> dict[str, Any]:
    return {"orphans": {k: {"archives": len(n), "last": n[-1]} for k, n in orphans(config, store).items()}}


def refresh_repositories(config: Config, stores: Mapping[str, BackupStore], clock: Clock = utcnow) -> bool:
    """Refreshes the size and the orphans of every destination's repository, apart; True if one failed."""
    sizes, found = repositories_cache(config), orphans_cache(config)
    entries = []
    for dest, store in stores.items():
        entries.append(sizes.refresh(dest, lambda s=store: _sizes(s), clock))
        entries.append(found.refresh(dest, lambda s=store: _orphans(config, s), clock))
    return any(e.error for e in entries)


def refresh_all(config: Config, stores: Mapping[str, BackupStore], clock: Clock = utcnow) -> int:
    """Refreshes every site and repository, and drops what no longer exists; exit status 1 if one failed."""
    failed = False
    for name in sorted(config.backed_up):
        entry = refresh(config, name, stores, clock)
        data = entry.value or {}
        failed |= bool(entry.error) or any("error" in d for d in data.get("destinations", {}).values())
    failed |= refresh_repositories(config, stores, clock)
    inventory_cache(config).gc(config.backed_up)
    repositories_cache(config).gc(stores)
    orphans_cache(config).gc(stores)
    _remove_legacy_files(config)
    return 1 if failed else 0


def _remove_legacy_files(config: Config) -> None:
    """The flat files of before the cache module (v4.3); drop with the next major."""
    legacy = config.state_dir / "backups"
    for path in (*(legacy / f"{n}.json" for n in config.backed_up), legacy / "_destinations.json"):
        path.unlink(missing_ok=True)


def _aged(config: Config, info: dict[str, Any], now: datetime) -> dict[str, Any]:
    """INFO of a destination with `age_seconds` and `stale`, as of NOW."""
    if config.backups is None:
        raise BackupError("no backup destinations configured")
    if "error" in info and "archives" not in info:  # never read: no facts to age
        return {**info, "stale": True}
    when = parse_time(info.get("last_time"))
    if when is None:
        return {**info, "age_seconds": None, "stale": True}
    age = int((now - when).total_seconds())
    return {**info, "age_seconds": age, "stale": "error" in info or age > config.backups.stale_after_hours * 3600}


def view(config: Config, name: str, entry: Entry[dict[str, Any]], last_run: Any, now: datetime) -> dict[str, Any]:
    """What `muelle backups` shows of site NAME: the cached facts, aged to NOW.

    `stale` is also true when the inventory is missing or older than `MAX_AGE`: the backups
    may have stopped and nobody refreshed the inventory since."""
    data = entry.value or {}
    destinations = {d: _aged(config, info, now) for d, info in data.get("destinations", {}).items()}
    return {
        "site": name,
        "kind": config.sites[name].kind,
        "cache": entry.describe(now, MAX_AGE),
        "stale": not entry.fresh(now, MAX_AGE) or any(d["stale"] for d in destinations.values()),
        "destinations": destinations,
        "last_run": last_run,
    }


def read_run(config: Config, name: str) -> Any:
    try:
        return json.loads(run_path(config, name).read_text())
    except OSError, ValueError:
        return None


def read_view(config: Config, name: str, now: datetime | None = None) -> dict[str, Any]:
    return view(config, name, inventory_cache(config).read(name), read_run(config, name), now or utcnow())


def read_repositories(config: Config, now: datetime | None = None) -> dict[str, Any]:
    """Size and orphans of each configured destination's repository, with the age of each."""
    moment = now or utcnow()
    out: dict[str, Any] = {}
    for dest in config.backups.destinations if config.backups else ():
        sizes, found = repositories_cache(config).read(dest), orphans_cache(config).read(dest)
        out[dest] = {
            **{k: v for k, v in (sizes.value or {}).items() if k in ("total_size", "deduplicated_size")},
            **{k: v for k, v in (found.value or {}).items() if k == "orphans"},
            "cache": sizes.describe(moment, MAX_AGE),
            "orphans_cache": found.describe(moment, MAX_AGE),
        }
    return out
