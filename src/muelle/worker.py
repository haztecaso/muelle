"""Deploy worker.

Forked by muelle-receive (receive.detach_worker). Reads the already-validated payload from the
pending directory, deploys or tears down, and keeps the status file updated.
"""

import json
import shutil
import signal
import tempfile
import traceback
from collections.abc import Callable
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any

from . import index, protocol
from .archive import ArchiveError, extract
from .config import Config
from .download import DownloadError, download, sha256_file
from .state import StateDir, utc_now, write_json_atomic

type Downloader = Callable[..., None]


class DeployError(Exception):
    pass


class Terminated(BaseException):
    """Raised on SIGTERM (e.g. service restart) so the failure gets recorded."""


@dataclass(frozen=True)
class Job:
    id: str
    site: str
    action: str
    env: str
    branch: str
    sha: str
    sha256: str
    artifact_url: str
    token: str
    run_url: str

    @classmethod
    def from_payload(cls, id: str, payload: dict[str, Any]) -> Job:
        return cls(**{f.name: str(payload.get(f.name) or "") for f in fields(cls)} | {"id": id})


def log(message: str) -> None:
    print(message, flush=True)


def subdirs(directory: Path) -> list[Path]:
    if not directory.is_dir():
        return []
    return [p for p in directory.iterdir() if p.is_dir() and not p.is_symlink() and not p.name.startswith(".")]


def prune(dirs: list[Path], keep: int, key: Callable[[Path], float], protect: str = "") -> None:
    """Removes DIRS beyond the newest KEEP (ranked by KEY), never PROTECT."""
    for path in sorted(dirs, key=key, reverse=True)[keep:]:
        if path.name != protect:
            log(f"pruning {path}")
            shutil.rmtree(path)


def mtime(path: Path) -> float:
    return path.stat().st_mtime if path.exists() else 0


def preview_slots(site_dir: Path) -> list[Path]:
    return [p for p in subdirs(site_dir) if protocol.is_preview_slot(p.name)]


def slots(site_dir: Path) -> list[Path]:
    """prod, next, then previews newest first."""
    order = {"prod": 0, "next": 1}
    found = [p for p in subdirs(site_dir) if p.name in order or protocol.is_preview_slot(p.name)]
    found.sort(key=lambda p: mtime(p / "meta.json"), reverse=True)
    found.sort(key=lambda p: order.get(p.name, 2))
    return found


def deploy(config: Config, job: Job, state: StateDir, fetch: Downloader = download) -> str:
    """Installs the artifact as the slot's current release; returns the slot URL."""
    site_dir = config.base_dir / job.site
    slot_dir = site_dir / protocol.slot_for(job.site, job.env, job.branch, job.sha)
    url = config.slot_url(job.site, job.env, job.branch, job.sha)
    releases = slot_dir / "releases"
    release = releases / job.sha

    state.write_status(job.id, "in_progress", "downloading", url)
    releases.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=slot_dir, prefix=".tmp.") as tmp_name:
        tmp = Path(tmp_name)
        artifact = tmp / "artifact"
        fetch(job.artifact_url, artifact, token=job.token, max_bytes=config.max_artifact_bytes)
        if sha256_file(artifact) != job.sha256:
            raise DeployError("sha256 mismatch")

        state.write_status(job.id, "in_progress", "extracting", url)
        root = tmp / "root"
        extract(
            artifact,
            root,
            max_bytes=config.max_extracted_bytes,
            max_files=config.max_artifact_files,
        )

        if release.exists():
            shutil.rmtree(release)
        root.rename(release)
    release.touch()

    current_tmp = slot_dir / ".current.tmp"
    current_tmp.unlink(missing_ok=True)
    current_tmp.symlink_to(Path("releases") / job.sha)
    current_tmp.replace(slot_dir / "current")

    write_json_atomic(
        slot_dir / "meta.json",
        {
            "site": job.site,
            "env": job.env,
            "branch": job.branch,
            "sha": job.sha,
            "run_url": job.run_url,
            "deployed_at": utc_now(),
        },
    )

    prune(subdirs(releases), config.keep_releases, mtime, protect=job.sha)
    if job.env == "preview":
        prune(preview_slots(site_dir), config.keep_previews, lambda slot: mtime(slot / "meta.json"))
    log(f"deployed {url}")
    return url


def current_release(slot_dir: Path) -> str:
    """Name of the release `current` points to, "" if none."""
    try:
        return (slot_dir / "current").readlink().name
    except OSError:
        return ""


def teardown(config: Config, site: str, branch: str) -> int:
    """Removes every preview of BRANCH; returns how many."""
    removed = 0
    for slot in preview_slots(config.base_dir / site):
        if index.read_meta(slot).get("branch") == branch:
            log(f"removing preview {slot.name}")
            shutil.rmtree(slot)
            removed += 1
    log(f"removed {removed} preview(s) for branch {branch}")
    return removed


def teardown_message(removed: int) -> str:
    """The public status of a teardown: how many previews went, never the branch."""
    return f"teardown done: {removed} preview(s) removed"


def refresh_index(config: Config, settled: index.Settled | None = None) -> None:
    """Best effort: a listing that fails to render must not fail the job."""
    try:
        index.write(config, settled)
    except Exception as e:
        log(f"index refresh failed: {type(e).__name__}: {e}")


def process(config: Config, job: Job, fetch: Downloader = download) -> None:
    state = config.state
    (config.base_dir / job.site).mkdir(parents=True, exist_ok=True)
    # lists the job as deploying, also while it waits for the site lock
    refresh_index(config)
    with state.lock(job.site):
        log(f"[{utc_now()}] {job.action} site={job.site} env={job.env} branch={job.branch} sha={job.sha}")
        match job.action:
            case "deploy":
                url = deploy(config, job, state, fetch)
                message = f"deployed {job.sha}"
            case "teardown":
                removed = teardown(config, job.site, job.branch)
                url, message = "", teardown_message(removed)
            case action:
                raise DeployError(f"invalid action '{action}'")
        # the listing first: a client that sees `success` finds the result in it
        refresh_index(config, {job.id: ("success", message)})
        state.write_status(job.id, "success", message, url)


def _raise_terminated(signum: int, _frame: object) -> None:
    raise Terminated(f"killed by signal {signum}")


def run(config: Config, id: str, fetch: Downloader = download) -> int:
    """Entry point of the detached worker process: a kill is recorded as a failure."""
    signal.signal(signal.SIGTERM, _raise_terminated)
    signal.signal(signal.SIGINT, _raise_terminated)
    return process_pending(config, id, fetch)


def process_pending(config: Config, id: str, fetch: Downloader = download) -> int:
    """Processes pending job ID, recording any failure in its status file."""
    state = config.state
    url = ""
    try:
        pending = state.pending_path(id)
        payload = json.loads(pending.read_text())
        pending.unlink()
        job = Job.from_payload(id, payload)
        if job.action == "deploy":
            url = config.slot_url(job.site, job.env, job.branch, job.sha)
        process(config, job, fetch)
        return 0
    except (DeployError, DownloadError, ArchiveError, Terminated) as e:
        # written for CI: safe to show on the public status endpoint
        message = str(e)
        log(f"failed: {message}")
    except Exception as e:
        # may hold host paths or other internals: full detail in the log only
        log(f"failed: {type(e).__name__}: {e}")
        log(traceback.format_exc())
        message = f"internal error (see host log {id})"
    refresh_index(config, {id: ("failure", f"failed: {message}")})
    state.write_status(id, "failure", f"failed: {message}", url)
    return 1
