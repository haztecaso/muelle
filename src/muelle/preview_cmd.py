"""`muelle preview ...`: the main host's side of backup previews.

Each command is a job on the executor named by `previews.executor`; the
agent there (muelle.agent) does the work. The main host only decides *what*:
which site, which archive, how long.
"""

import json
import re
from typing import IO, Any

from . import backup_inventory, preview
from .config import Config
from .executor import Executor, ExecutorError, make_executor, wait
from .wordpress import WordPressSite

UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400}


class PreviewCmdError(Exception):
    pass


def parse_ttl(text: str) -> int:
    """Seconds in TEXT: a number of seconds, or a number followed by s, m, h or d (`90m`)."""
    m = re.fullmatch(r"(\d+)([smhd]?)", text)
    if not m:
        raise PreviewCmdError(f"invalid duration {text!r} (e.g. 90m, 2h)")
    return int(m[1]) * UNITS[m[2] or "s"]


def _executor(config: Config) -> Executor:
    if config.previews is None:
        raise PreviewCmdError("previews are not enabled on this host (services.muelle.previews.enable)")
    try:
        return make_executor(config, config.previews.executor)
    except ExecutorError as e:
        raise PreviewCmdError(str(e)) from None


def _run(config: Config, action: str, params: dict[str, Any], timeout: float = 900) -> dict[str, Any]:
    ex = _executor(config)
    try:
        record = wait(ex, ex.submit(action, params), timeout=timeout)
        if record["state"] == "failed":
            raise PreviewCmdError(f"{action} failed: {record['error']}\n{ex.log(record['id']).strip()}")
    except ExecutorError as e:
        raise PreviewCmdError(str(e)) from None
    return record["result"]


def start(
    config: Config, site_name: str, archive: str | None, destination: str | None, ttl: str | None, out: IO[str]
) -> None:
    site = config.sites.get(site_name)
    if not isinstance(site, WordPressSite) or site.backup is None or config.backups is None or config.previews is None:
        if config.previews is None:
            raise PreviewCmdError("previews are not enabled on this host (services.muelle.previews.enable)")
        raise PreviewCmdError(f"site {site_name!r} has no WordPress backup to preview")
    if not site.domain:
        raise PreviewCmdError(f"site {site_name!r} has no domain")
    dest = destination or sorted(config.backups.destinations)[0]
    if dest not in config.backups.destinations:
        raise PreviewCmdError(f"unknown destination {dest!r} (known: {', '.join(config.backups.destinations)})")
    if archive is None:
        # a default for convenience: the cache may be old, the agent mounts the archive or fails
        last = backup_inventory.read_view(config, site_name)["destinations"].get(dest, {}).get("last")
        if not last:
            raise PreviewCmdError(f"no archive of {site_name} known in {dest}; name one")
        archive = last
    try:
        label = preview.label_for(site_name, archive)
    except Exception as e:
        raise PreviewCmdError(str(e)) from None
    seconds = parse_ttl(ttl) if ttl else config.previews.default_ttl
    result = _run(
        config,
        "preview.start",
        {
            "site": site_name, "archive": archive, "destination": dest, "root": str(site.root),
            "dump_dir": str(site.backup.dump_dir), "public_host": f"{label}.{config.domain}",
            "origin_host": site.domain, "ttl": seconds,
        },
    )  # fmt: skip
    result["url"] = f"https://{result['public_host']}/"
    json.dump(result, out, indent=2)
    out.write("\n")


def stop(config: Config, label: str, out: IO[str]) -> None:
    json.dump(_run(config, "preview.stop", {"label": label}), out, indent=2)
    out.write("\n")


def extend(config: Config, label: str, ttl: str, out: IO[str]) -> None:
    json.dump(_run(config, "preview.extend", {"label": label, "seconds": parse_ttl(ttl)}), out, indent=2)
    out.write("\n")


def listing(config: Config, out: IO[str]) -> None:
    json.dump(_run(config, "preview.list", {}), out, indent=2)
    out.write("\n")
