"""Site inventory (`muelle inventory`): what is deployed or installed in each site.

Static sites are read directly from baseDir (muelle owns their files); sites
with a helper (WordPress) are asked through it. Every inventory carries
`site`, `kind` and `generated_at`, then the kind's own fields, and is cached
in `<stateDir>/inventory/<site>.json`: refreshed daily by
muelle-inventory.timer and on demand with `--refresh`. A failure to collect
is cached too, as `error`, so readers see when and why it failed.
"""

import json
from datetime import timedelta
from pathlib import Path
from typing import Any

from . import helper, protocol, worker
from .config import Config
from .index import read_meta
from .prune import deployed_at
from .sites import StaticSite, usage
from .state import utc_now, write_json_atomic
from .wordpress import WordPressSite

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
    """The inventory of site NAME, collected now."""
    site = config.sites[name]
    if "inventory" not in site.capabilities:
        raise InventoryError(f"site {name} has no inventory")
    envelope = {"site": name, "kind": site.kind, "generated_at": utc_now()}
    match site:
        case WordPressSite():
            try:
                return envelope | helper.request(site, "inventory")
            except helper.HelperError as e:
                return envelope | {"error": str(e)}
        case StaticSite():
            return envelope | static(config, site)
        case _:
            raise InventoryError(f"no inventory for sites of kind {site.kind}")


def path(config: Config, name: str) -> Path:
    return config.state_dir / "inventory" / f"{name}.json"


def read(config: Config, name: str) -> dict[str, Any] | None:
    try:
        return json.loads(path(config, name).read_text())
    except OSError, ValueError:
        return None


def get(config: Config, name: str, fresh: bool = False) -> dict[str, Any]:
    """The cached inventory of NAME; collected (and cached) if FRESH or missing."""
    if not fresh and (cached := read(config, name)) is not None:
        return cached
    inv = collect(config, name)
    write_json_atomic(path(config, name), inv)
    return inv
