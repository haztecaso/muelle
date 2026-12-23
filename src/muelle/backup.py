"""Site backups: one archive per site holding its files and database dump, in every destination.

`muelle-backup run [site]` (muelle-backup.service, daily; `muelle-backup@<site>.service` for one site)
walks the sites in series. A failure of one site or destination is recorded and
the run goes on. Per site: the helper (as the site's user) switches maintenance
mode and dumps the database into the site's dump directory; `BackupStore.create` archives
the site's root and the dump; host-side destinations are pruned (the site's
archives only); the result is written to `<stateDir>/backups/<site>.run.json`.
At the end of a run a pruned destination is compacted if `compactEveryDays`
have passed since its last compaction (`<stateDir>/backups/_compact.json`). A lock per
destination, taken before maintenance mode, keeps concurrent runs from waiting
on each other in it.

`muelle-backup orphan <kind>_<site>` (`muelle-backup-orphan@<kind>_<site>.service`)
deletes the archives of a site that is no longer backed up: retention never
reaches them.
"""

import fcntl
import json
import os
import shlex
import sys
import traceback
from collections.abc import Callable, Generator, Iterable, Mapping
from contextlib import contextmanager, suppress
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from . import helper
from .backup_config import Backups
from .config import Config
from .sites import Site
from .state import utc_now, write_json_atomic
from .store import BackupStore, BorgError, BorgStore
from .wordpress import WordPressSite

STAMP = "%Y%m%dT%H%M%SZ"


class BackupError(Exception):
    pass


def archive_name(site: Site, now: datetime) -> str:
    return f"{site.kind}_{site.name}_{now.strftime(STAMP)}"


def archive_glob(site: Site) -> str:
    """Matches the archives of SITE only: site names contain hyphens, so the stamp is spelled out."""
    return f"{site.kind}_{site.name}_" + "[0-9]" * 8 + "T" + "[0-9]" * 6 + "Z"


def exclude_patterns(root: Path, relative: Iterable[str]) -> list[str]:
    """borg `fm:` patterns (no leading slash) excluding the contents of each directory under ROOT.

    `sh:<dir>/**` would exclude the directory too; `fm:<dir>/*` matches only what is inside it."""
    base = root.as_posix().lstrip("/")
    return [f"fm:{base}/{rel.strip('/')}/*" for rel in relative]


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


Request = Callable[..., Any]


def _now() -> datetime:
    return datetime.now(UTC)


def run_path(config: Config, name: str) -> Path:
    return config.state_dir / "backups" / f"{name}.run.json"


def _archive(
    backups: Backups,
    site: WordPressSite,
    dest: str,
    store: BackupStore,
    name: str,
    paths: list[Path],
    excludes: list[str],
) -> dict[str, Any]:
    entry: dict[str, Any] = {"ok": False, "archive": name}
    try:
        store.create(name, paths, excludes)
        entry["ok"] = True
        if backups.destinations[dest].prune == "host":
            try:
                store.prune(archive_glob(site), backups.retention)
                entry["pruned"] = True
            except BorgError as e:
                entry["prune_error"] = str(e)
    except BorgError as e:
        entry["error"] = str(e)
    return entry


def run_site(
    config: Config,
    name: str,
    stores: Mapping[str, BackupStore],
    request: Request = helper.request,
    now: Callable[[], datetime] = _now,
) -> dict[str, Any]:
    """Backs up site NAME to every store; returns (and records) the result. Never raises for a failed backup."""
    site = config.sites[name]
    if not isinstance(site, WordPressSite) or site.backup is None or config.backups is None:
        raise BackupError(f"site {name} has no backup")
    mode = site.backup.maintenance_mode
    archive = archive_name(site, now())
    paths = [site.root, site.backup.dump_dir / "db.sql"]
    excludes = exclude_patterns(site.root, site.backup.excludes)
    result: dict[str, Any] = {"site": name, "kind": site.kind, "started": utc_now(), "destinations": {}, "error": None}
    switched_on = False
    with locked(config.state_dir, stores):
        try:
            if mode != "off":
                result["maintenance_was_active"] = bool(request(site, "maintenance", {"state": "status"})["active"])
                if not result["maintenance_was_active"]:
                    request(site, "maintenance", {"state": "on"})
                    switched_on = True
            request(site, "dump")
            if switched_on and mode == "dump":
                request(site, "maintenance", {"state": "off"})
                switched_on = False
            for dest, store in stores.items():
                result["destinations"][dest] = _archive(config.backups, site, dest, store, archive, paths, excludes)
        except helper.HelperError as e:
            result["error"] = str(e)
        except Exception as e:  # a failed run must leave its record, whatever went wrong
            traceback.print_exc()
            result["error"] = f"unexpected {type(e).__name__}: {e}"
        finally:
            if switched_on:
                try:
                    request(site, "maintenance", {"state": "off"})
                except Exception as e:
                    result["error"] = f"{result['error'] or ''} maintenance mode may still be ON: {e}".strip()
            with suppress(Exception):
                request(site, "cleanup")
    result["ok"] = result["error"] is None and all(d["ok"] for d in result["destinations"].values())
    result["finished"] = utc_now()
    write_json_atomic(run_path(config, name), result)
    return result


def make_stores(config: Config, credentials: Path) -> dict[str, BackupStore]:
    """One BorgStore per destination; its secrets are the systemd credentials in CREDENTIALS."""
    if config.backups is None:
        raise BackupError("no backup destinations configured")
    stores: dict[str, BackupStore] = {}
    for name, dest in config.backups.destinations.items():
        env: dict[str, str] = {}
        if not dest.passphrase:
            # declared unencrypted: borg would otherwise ask before using it
            env["BORG_UNKNOWN_UNENCRYPTED_REPO_ACCESS_IS_OK"] = "yes"
        if dest.passphrase:
            env["BORG_PASSCOMMAND"] = f"cat {shlex.quote(str(credentials / f'pass-{name}'))}"
        if dest.ssh_key:
            key = shlex.quote(str(credentials / f"key-{name}"))
            env["BORG_RSH"] = f"ssh -i {key} -o IdentitiesOnly=yes -o BatchMode=yes"
        stores[name] = BorgStore(dest.repo, env)
    return stores


def run(config: Config, stores: Mapping[str, BackupStore], only: str | None = None) -> int:
    """Backs up every site with a backup (or ONLY); exit status 1 if any failed.

    Refreshes the inventory after each site and the repositories at the end."""
    from . import backup_inventory

    names = [only] if only else sorted(config.backed_up)
    if only and only not in config.backed_up:
        print(f"muelle-backup: site {only} has no backup", file=sys.stderr)
        return 1
    failed = 0
    pruned: set[str] = set()
    for name in names:
        try:
            result = run_site(config, name, stores)
            ok = result["ok"]
            pruned |= {d for d, entry in result["destinations"].items() if entry.get("pruned")}
        except Exception:
            traceback.print_exc()
            ok = False
        failed += not ok
        print(f"muelle-backup: {name}: {'ok' if ok else 'FAILED'}", file=sys.stderr)
        try:
            backup_inventory.refresh(config, name, stores)
        except Exception:
            traceback.print_exc()
    try:
        # also after a run of one site, so the sizes are never older than the last backup
        backup_inventory.refresh_repositories(config, stores)
    except Exception:
        traceback.print_exc()
    failed += _compact(config, {d: stores[d] for d in sorted(pruned)})
    return 1 if failed else 0


def _compact_path(config: Config) -> Path:
    return config.state_dir / "backups" / "_compact.json"


def _compacted(config: Config) -> dict[str, str]:
    try:
        return json.loads(_compact_path(config).read_text())
    except OSError, ValueError:
        return {}


def _record_compact(config: Config, dest: str, now: datetime) -> None:
    write_json_atomic(_compact_path(config), {**_compacted(config), dest: now.strftime(STAMP)})


def _compact(config: Config, stores: Mapping[str, BackupStore], now: Callable[[], datetime] = _now) -> int:
    """Compacts each of STORES not compacted in the last `compact_every_days`; returns how many failed.

    Compacting only frees space, so skipping it is safe: the garbage waits for the next due run."""
    if config.backups is None:
        return 0
    every = timedelta(days=config.backups.compact_every_days)
    failed = 0
    for dest, store in stores.items():
        try:
            with locked(config.state_dir, [dest]):
                last = _compacted(config).get(dest)
                if last and now() - datetime.strptime(last, STAMP).replace(tzinfo=UTC) < every:
                    continue
                store.compact()
                _record_compact(config, dest, now())
        except (BorgError, ValueError) as e:
            print(f"muelle-backup: compact {dest}: {e}", file=sys.stderr)
            failed += 1
    return failed


def delete_orphan(config: Config, stores: Mapping[str, BackupStore], key: str) -> int:
    """Deletes the archives of orphan KEY (`<kind>_<site>`) in the destinations pruned by the host.

    Only what `backup_inventory.orphans` reports can go: a configured site, or a
    name that matches nothing, is refused. Destinations with `prune = "external"`
    are left alone (their key is not meant to delete); the exit status is 1 if
    any destination failed or KEY is an orphan in none of them."""
    from . import backup_inventory

    if config.backups is None:
        raise BackupError("no backup destinations configured")
    host = {d: s for d, s in stores.items() if config.backups.destinations[d].prune == "host"}
    failed = 0
    deleted = 0
    with locked(config.state_dir, host):
        for dest, store in host.items():
            try:
                found = backup_inventory.orphans(config, store)
                if key not in found:
                    print(f"muelle-backup: {dest}: no orphan archives for {key}", file=sys.stderr)
                    continue
                store.delete(backup_inventory.orphan_glob(key))
                deleted += 1
                store.compact()
                _record_compact(config, dest, _now())
                print(f"muelle-backup: {dest}: deleted {len(found[key])} archives of {key}", file=sys.stderr)
            except BorgError as e:
                print(f"muelle-backup: {dest}: {e}", file=sys.stderr)
                failed += 1
    for dest in set(stores) - set(host):
        print(f"muelle-backup: {dest}: prune is external, not touched", file=sys.stderr)
    if host and not deleted and not failed:
        print(f"muelle-backup: {key} is not an orphan in any destination: nothing deleted", file=sys.stderr)
        failed = 1
    try:
        backup_inventory.refresh_all(config, stores)
    except Exception:
        traceback.print_exc()
    return 1 if failed else 0


def main() -> int:
    import argparse

    p = argparse.ArgumentParser(prog="muelle-backup", description="muelle site backups (run by systemd)")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("run", help="back up the sites").add_argument("site", nargs="?")
    sub.add_parser("inventory", help="refresh the backup inventory")
    sub.add_parser("orphan", help="delete the archives of a site no longer backed up").add_argument("key")
    args = p.parse_args()
    config = Config.load()
    if config.backups is None:
        raise SystemExit("muelle-backup: no backup destinations configured")
    stores = make_stores(config, Path(os.environ.get("CREDENTIALS_DIRECTORY", "/nonexistent")))
    if args.command == "run":
        return run(config, stores, args.site)
    if args.command == "orphan":
        return delete_orphan(config, stores, args.key)
    from . import backup_inventory

    return backup_inventory.refresh_all(config, stores)
