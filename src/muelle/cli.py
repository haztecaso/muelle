"""muelle: admin CLI on the host.

Operations that should not depend on CI being available. Reads the same
MUELLE_CONFIG and takes the same locks as the worker; the NixOS module's
`muelle` wrapper sets MUELLE_CONFIG and runs it as the muelle user.

Commands that change slots (prune, teardown, rm) are recorded like hook
requests: a `host-...` status file and log, then the listing is refreshed.
"""

import argparse
import json
import os
import re
import secrets
import shutil
import sys
import time
from collections.abc import Generator, Mapping, Sequence
from contextlib import contextmanager, redirect_stdout
from datetime import UTC, datetime
from pathlib import Path
from typing import IO, Any

from . import backup_inventory, certs, index, inventory, preview_cmd, protocol, worker
from . import prune as prune_mod
from .cache import utcnow
from .config import Config
from .sites import Site
from .state import utc_now


class CliError(Exception):
    pass


def _site(
    config: Config, name: str, among: Mapping[str, Site] | None = None, why: str = "is not deployed from CI"
) -> str:
    """NAME if it is one of AMONG (default: sites deployed from CI); WHY explains the others."""
    known = config.deployable if among is None else among
    if name in known:
        return name
    if name in config.sites:
        raise CliError(f"site '{name}' ({config.sites[name].kind}) {why}")
    raise CliError(f"unknown site '{name}' (known: {', '.join(known)})")


def _sites(config: Config, name: str | None) -> list[str]:
    return [_site(config, name)] if name else list(config.deployable)


def _slot(slot: str) -> str:
    if slot not in ("prod", "next") and not protocol.is_preview_slot(slot):
        raise CliError(f"invalid slot '{slot}' (prod, next or a preview hash)")
    return slot


def _when(path: Path) -> str:
    return datetime.fromtimestamp(path.stat().st_mtime, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _table(rows: list[list[str]], out: IO[str]) -> None:
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))] if rows else []
    for row in rows:
        print("  ".join(cell.ljust(w) for cell, w in zip(row, widths, strict=True)).rstrip(), file=out)


def status(config: Config, sites: list[str], out: IO[str]) -> None:
    for site in sites:
        print(f"{site}  {config.sites[site].prod_url}", file=out)
        rows = [["  slot", "branch", "current", "releases", "deployed", "url"]]
        for slot in worker.slots(config.base_dir / site):
            meta = index.read_meta(slot)
            current = worker.current_release(slot)
            rows.append(
                [
                    f"  {slot.name}",
                    str(meta.get("branch", "-")),
                    current[:12] or "-",
                    str(len(worker.subdirs(slot / "releases"))),
                    str(meta.get("deployed_at", "-")),
                    config.url_for(site, slot.name),
                ]
            )
        if len(rows) == 1:
            print("  nothing deployed", file=out)
        else:
            _table(rows, out)


def releases(config: Config, site: str, slot: str, out: IO[str]) -> None:
    slot_dir = config.base_dir / site / _slot(slot)
    if not slot_dir.is_dir():
        raise CliError(f"no slot '{slot}' for site '{site}'")
    current = worker.current_release(slot_dir)
    rels = sorted(worker.subdirs(slot_dir / "releases"), key=worker.mtime, reverse=True)
    _table([["*" if r.name == current else " ", r.name, _when(r)] for r in rels], out)


JOB_COLUMNS = ("updated", "state", "id", "site", "action", "env", "branch", "message")


def jobs(config: Config, limit: int, site: str | None, out: IO[str]) -> None:
    entries = [e for e in config.state.jobs() if site is None or e.get("site") == site]
    _table([[str(e.get(k) or "-") for k in JOB_COLUMNS] for e in entries[:limit]], out)


_ID = re.compile(r"[A-Za-z0-9-]+")


def show_log(config: Config, id: str, out: IO[str]) -> None:
    if not _ID.fullmatch(id):
        raise CliError("invalid id")
    path = config.state.log_path(id)
    if not path.exists():
        raise CliError(f"no log for '{id}'")
    out.write(path.read_text())


class _Tee:
    def __init__(self, *streams: IO[str]) -> None:
        self.streams = streams

    def write(self, data: str) -> int:
        for s in self.streams:
            s.write(data)
            s.flush()
        return len(data)

    def flush(self) -> None:
        for s in self.streams:
            s.flush()


class HostJob:
    """What a host action reports once it succeeds: `message` is the public status (default `<public> done`)."""

    def __init__(self, message: str) -> None:
        self.message = message


@contextmanager
def host_job(
    config: Config, description: str, out: IO[str], public: str | None = None, **job: str
) -> Generator[HostJob]:
    """Records a host action like a hook request: job and status files, log, then the listing.

    DESCRIPTION goes to the log; PUBLIC (default: the same) to the status file, which /status/
    serves, so it must not name a branch."""
    public = public or description
    result = HostJob(f"{public} done")
    id = f"host-{int(time.time())}-{secrets.token_hex(4)}"
    state = config.state
    state.write_job(id, **job)
    state.write_status(id, "in_progress", public)
    # same mode as the worker's logs
    fd = os.open(state.log_path(id), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o640)
    with os.fdopen(fd, "a") as log, redirect_stdout(_Tee(out, log)):
        worker.log(f"[{utc_now()}] {description} (host)")
        try:
            yield result
            index.write(config)
        except BaseException as e:
            worker.log(f"failed: {e!r}")
            state.write_status(id, "failure", f"failed: {public}")
            raise
    state.write_status(id, "success", result.message)


def teardown(config: Config, site: str, branch: str, out: IO[str]) -> None:
    job = {"site": site, "action": "teardown", "env": "preview", "branch": branch}
    with host_job(config, f"teardown of {branch}", out, public="teardown", **job) as done, config.state.lock(site):
        done.message = worker.teardown_message(worker.teardown(config, site, branch))


def rm(config: Config, site: str, slot: str, out: IO[str]) -> None:
    if _slot(slot) == "prod":
        raise CliError("refusing to remove prod")
    slot_dir = config.base_dir / site / slot
    if not slot_dir.is_dir():
        raise CliError(f"no slot '{slot}' for site '{site}'")
    job = {"site": site, "action": "rm", "env": "next" if slot == "next" else "preview", "slot": slot}
    with host_job(config, f"rm {site}/{slot}", out, **job), config.state.lock(site):
        worker.log(f"removing {slot_dir}")
        shutil.rmtree(slot_dir)


def prune(config: Config, sites: list[str], out: IO[str]) -> None:
    with host_job(config, f"prune {' '.join(sites)}", out, site=",".join(sites), action="prune"):
        prune_mod.prune(config, sites=sites)


def show_inventory(config: Config, site: str | None, fresh: bool, quiet: bool, out: IO[str]) -> int:
    names = [_site(config, site, config.inventoried, "has no inventory")] if site else list(config.inventoried)
    result = {name: inventory.get(config, name, fresh=fresh) for name in names}
    if fresh and not site:
        inventory.cache(config).gc(inventory.cached(config))  # the timer's run: also drops removed sites
    if not quiet:
        json.dump(result, out, indent=2)
        out.write("\n")
    failed = [name for name, inv in result.items() if "error" in inv]
    if failed:
        print(f"muelle: inventory failed for {', '.join(failed)}", file=sys.stderr)
    return 1 if failed else 0


def show_backups(config: Config, site: str | None, out: IO[str]) -> int:
    names = [_site(config, site, config.backed_up, "has no backup")] if site else sorted(config.backed_up)
    now = utcnow()
    sites = {name: backup_inventory.read_view(config, name, now) for name in names}
    json.dump({"sites": sites, "destinations": backup_inventory.read_repositories(config, now)}, out, indent=2)
    out.write("\n")
    unknown = [n for n, v in sites.items() if not v["cache"]["fresh"]]
    stale = [n for n, v in sites.items() if n not in unknown and v["stale"]]
    failed = [n for n, v in sites.items() if n not in unknown + stale and _last_run_failed(v)]
    if unknown:
        hours = int(backup_inventory.MAX_AGE.total_seconds() // 3600)
        print(
            f"muelle: the backup inventory of {', '.join(unknown)} is missing or older than {hours}h "
            "(muelle-backups-inventory.timer is not refreshing it)",
            file=sys.stderr,
        )
    if stale:
        print(f"muelle: no recent backup for {', '.join(stale)}", file=sys.stderr)
    if failed:
        print(f"muelle: the last backup run failed for {', '.join(failed)}", file=sys.stderr)
    return 1 if unknown or stale or failed else 0


def _last_run_failed(inventory: dict[str, Any] | None) -> bool:
    run = (inventory or {}).get("last_run")
    return isinstance(run, dict) and run.get("ok") is False


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="muelle", description="muelle admin CLI")
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("status", help="slots, current release and URL of each site")
    s.add_argument("site", nargs="?")
    s = sub.add_parser("releases", help="kept releases of a slot (* = current)")
    s.add_argument("site")
    s.add_argument("slot", help="prod, next or a preview hash")
    s = sub.add_parser("prune", help="apply previewTtlDays, keepPreviews and keepReleases now")
    s.add_argument("site", nargs="?")
    s.add_argument("--no-record", action="store_true", help="no host job (used by muelle-prune.timer)")
    s = sub.add_parser("teardown", help="remove every preview of a branch")
    s.add_argument("site")
    s.add_argument("branch")
    s = sub.add_parser("rm", help="remove one next or preview slot")
    s.add_argument("site")
    s.add_argument("slot")
    sub.add_parser("index", help="rebuild the listing")
    s = sub.add_parser("jobs", help="recent jobs, newest first")
    s.add_argument("site", nargs="?")
    s.add_argument("-n", type=int, default=20, help="how many (default 20)")
    s = sub.add_parser("log", help="log of a job")
    s.add_argument("id")
    s = sub.add_parser("inventory", help="what is deployed or installed in each site, as JSON")
    s.add_argument("site", nargs="?")
    s.add_argument("--refresh", action="store_true", help="collect now instead of reading the cache")
    s.add_argument("-q", "--quiet", action="store_true", help="print nothing (used by muelle-inventory.timer)")
    s = sub.add_parser(
        "backups", help="backups of each site per destination, as JSON (exit 1 if stale or the last run failed)"
    )
    s.add_argument("site", nargs="?")
    s = sub.add_parser("preview", help="temporary copies of a site as of a backup (experimental)")
    psub = s.add_subparsers(dest="preview_command", required=True)
    ps = psub.add_parser("start", help="start a preview of the latest archive, or of ARCHIVE")
    ps.add_argument("site")
    ps.add_argument("archive", nargs="?")
    ps.add_argument("--destination", help="backup destination (default: the first)")
    ps.add_argument("--ttl", help="how long it lives, e.g. 90m or 2h (default: the module's)")
    ps = psub.add_parser("stop", help="stop a preview now")
    ps.add_argument("label")
    ps = psub.add_parser("extend", help="let a preview live for another TTL from now")
    ps.add_argument("label")
    ps.add_argument("ttl")
    psub.add_parser("list", help="running previews, with their time left, as JSON")
    s = sub.add_parser("certs", help="create a self-signed certificate and key for an executor connection")
    s.add_argument("name", help="file name, e.g. main or agent")
    s.add_argument(
        "--host", action="append", default=[], help="DNS name or IP clients connect to (server certificates)"
    )
    s.add_argument("--dir", type=Path, default=Path(), help="where to write NAME.crt and NAME.key (default: here)")
    s.add_argument(
        "--days",
        type=int,
        default=3650,
        help="validity in days (default 3650: pinned certificates are rotated by hand)",
    )
    return p


def make_certs(name: str, directory: Path, hosts: tuple[str, ...], days: int, out: IO[str]) -> None:
    try:
        cert, key = certs.generate(directory, name, days=days, hosts=hosts)
    except certs.CertError as e:
        raise CliError(str(e)) from None
    print(f"{cert}\n{key}", file=out)
    print(f"keep {key} where only its user reads it; copy {cert} to the other host to pin it", file=sys.stderr)


def run(argv: Sequence[str], config: Config, out: IO[str] = sys.stdout) -> int:
    args = _parser().parse_args(argv)
    try:
        match args.command:
            case "status":
                status(config, _sites(config, args.site), out)
            case "releases":
                releases(config, _site(config, args.site), args.slot, out)
            case "prune" if args.no_record:
                prune_mod.prune(config, sites=_sites(config, args.site))
            case "prune":
                prune(config, _sites(config, args.site), out)
            case "teardown":
                teardown(config, _site(config, args.site), args.branch, out)
            case "rm":
                rm(config, _site(config, args.site), args.slot, out)
            case "index":
                index.write(config)
            case "jobs":
                jobs(config, args.n, args.site and _site(config, args.site), out)
            case "log":
                show_log(config, args.id, out)
            case "inventory":
                return show_inventory(config, args.site, args.refresh, args.quiet, out)
            case "backups":
                return show_backups(config, args.site, out)
            case "preview":
                match args.preview_command:
                    case "start":
                        preview_cmd.start(config, args.site, args.archive, args.destination, args.ttl, out)
                    case "stop":
                        preview_cmd.stop(config, args.label, out)
                    case "extend":
                        preview_cmd.extend(config, args.label, args.ttl, out)
                    case "list":
                        preview_cmd.listing(config, out)
            case "certs":
                make_certs(args.name, args.dir, tuple(args.host), args.days, out)
    except (CliError, preview_cmd.PreviewCmdError) as e:
        print(f"muelle: {e}", file=sys.stderr)
        return 1
    return 0


def main() -> int:
    argv = sys.argv[1:]
    if argv[:1] == ["certs"]:
        # needs no host configuration: it runs anywhere, to prepare a host before its first switch
        args = _parser().parse_args(argv)
        try:
            make_certs(args.name, args.dir, tuple(args.host), args.days, sys.stdout)
        except CliError as e:
            print(f"muelle: {e}", file=sys.stderr)
            return 1
        return 0
    return run(argv, Config.load())
