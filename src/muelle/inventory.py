"""Site inventory (`muelle inventory`): what is deployed or installed in each site.

Every inventory has `site`, `kind` and `generated_at`, then the kind's own fields.

Static sites are read from baseDir (muelle owns their files) each time: it takes
milliseconds, so there is nothing to cache and nothing to go stale. Sites with a
helper (WordPress) are asked through it, which is slow, and cached (see `muelle.cache`)
in `<stateDir>/inventory/<site>.json`: refreshed daily by muelle-inventory.timer, on demand
with `--refresh`, and when it is missing or older than `MAX_AGE`. A refresh that fails keeps the
last good inventory, with `error` and the time of the attempt in its `cache` block.
"""

from datetime import timedelta
from pathlib import Path
from typing import Any

from . import helper, protocol, worker
from .cache import Cache, Clock, Spec, format_time, utcnow
from .config import Config
from .index import read_meta
from .prune import deployed_at
from .sites import StaticSite, usage
from .wordpress import WordPressSite

# a day for the timer plus slack: past this a read refreshes the inventory instead of showing it
MAX_AGE = timedelta(hours=26)
SPEC = Spec("inventory", MAX_AGE, "muelle-inventory.timer")

TIME = "%Y-%m-%dT%H:%M:%SZ"


class InventoryError(Exception):
    pass


def _slot(slot: Path, ttl: int | None) -> dict[str, Any]:
    meta = read_meta(slot)
    current = worker.current_release(slot)
    entry: dict[str, Any] = {
        "slot": slot.name,
        "branch": meta.get("branch"),
        "sha": meta.get("sha"),
        "deployed_at": meta.get("deployed_at"),
        "current": current or None,
        "releases": len(worker.subdirs(slot / "releases")),
        "disk_bytes": usage(slot)[0],
        "files": usage(slot / "releases" / current)[1] if current else 0,
    }
    if protocol.is_preview_slot(slot.name):
        entry["expires_at"] = (deployed_at(slot) + timedelta(days=ttl)).strftime(TIME) if ttl else None
    return entry


def static(config: Config, site: StaticSite) -> dict[str, Any]:
    site_dir = config.base_dir / site.name
    ttl = site.deploy.preview_ttl_days if site.deploy else None
    slots = [_slot(s, ttl) for s in worker.slots(site_dir)]
    last = next((j for j in config.state.jobs() if j.get("site") == site.name), None)
    return {
        "disk_bytes": usage(site_dir)[0],
        "slots": slots,
        "previews": sum(1 for s in slots if protocol.is_preview_slot(s["slot"])),
        "last_job": last and {k: last.get(k) for k in ("id", "action", "state", "updated")},
    }


def collect(config: Config, name: str) -> dict[str, Any]:
    """The kind's own fields of the inventory of site NAME, collected now.

    Raises `helper.HelperError` if a helper cannot be reached."""
    site = config.sites[name]
    if "inventory" not in site.capabilities:
        raise InventoryError(f"site {name} has no inventory")
    match site:
        case WordPressSite():
            return helper.request(site, "inventory")
        case StaticSite():
            return static(config, site)
        case _:
            raise InventoryError(f"no inventory for sites of kind {site.kind}")


def cache(config: Config) -> Cache[dict[str, Any]]:
    return Cache(config, SPEC)


def cached(config: Config) -> list[str]:
    """The sites whose inventory is cached: those that are not read directly."""
    return [name for name, site in config.inventoried.items() if not isinstance(site, StaticSite)]


def path(config: Config, name: str) -> Path:
    return cache(config).path(name)


def get(config: Config, name: str, fresh: bool = False, clock: Clock = utcnow) -> dict[str, Any]:
    """The inventory of NAME. A cached one is collected first if FRESH, missing or older than `MAX_AGE`."""
    site = config.sites[name]
    if "inventory" not in site.capabilities:
        raise InventoryError(f"site {name} has no inventory")
    now = clock()
    envelope: dict[str, Any] = {"site": name, "kind": site.kind}
    if not isinstance(site, StaticSite):
        store = cache(config)
        entry = store.read(name)
        if fresh or not entry.fresh(now, MAX_AGE):
            entry = store.refresh(name, lambda: collect(config, name), clock)
        envelope["generated_at"] = entry.generated_at and format_time(entry.generated_at)
        envelope["cache"] = entry.describe(now, MAX_AGE)
        if entry.error:
            envelope["error"] = entry.error
        return envelope | (entry.value or {})
    return envelope | {"generated_at": format_time(now)} | collect(config, name)
