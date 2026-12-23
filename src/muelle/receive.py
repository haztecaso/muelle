"""muelle-receive SITE

Run by webhook after the HMAC rule has passed, with the request body in
$MUELLE_PAYLOAD. Validates it against the Nix-declared site table, queues it in
the pending directory and detaches the worker. Announce and abort only update the
listing: no pending payload, no worker. Stdout is the HTTP response body; a
non-zero exit makes webhook answer 500 with the stderr message.
"""

import json
import os
import re
import sys
import time
import urllib.parse
from collections.abc import Callable
from typing import Any

from . import index, protocol
from .config import Config
from .state import StateDir


class Rejected(Exception):
    pass


_ID = re.compile(r"[A-Za-z0-9-]{8,96}")
_TS = re.compile(r"[0-9]{9,11}")
_BRANCH = re.compile(r"[A-Za-z0-9._/-]{1,200}")
_SHA = re.compile(r"[0-9a-f]{40}")
_SHA256 = re.compile(r"[0-9a-f]{64}")
_ARTIFACT_URL = re.compile(r"[A-Za-z0-9._/:?=&%-]+")
_RUN_ID = r"/actions/runs/[0-9]{1,20}"


def field(payload: dict[str, Any], key: str) -> str:
    """Reads KEY as a string; missing, null and false read as empty."""
    value = payload.get(key)
    if value is None or value is False:
        return ""
    return value if isinstance(value, str) else json.dumps(value)


def _check(pattern: re.Pattern[str], value: str, message: str) -> None:
    if not pattern.fullmatch(value):
        raise Rejected(message)


def validate(payload: object, hook_site: str, config: Config, now: int) -> str:
    """Checks a payload against the site table; returns the URL it deploys to ("" for a
    teardown) or raises Rejected with a reason."""
    if not isinstance(payload, dict):
        raise Rejected("payload is not a JSON object")

    protocol_version = field(payload, "protocol") or str(protocol.PROTOCOL)
    if protocol_version != str(protocol.PROTOCOL):
        raise Rejected(f"unsupported protocol '{protocol_version}' (this host speaks {protocol.PROTOCOL})")

    site = field(payload, "site")
    action = field(payload, "action")
    env = field(payload, "env")
    branch = field(payload, "branch")
    sha = field(payload, "sha")
    ts = field(payload, "ts")

    _check(_ID, field(payload, "id"), "invalid id")
    if site != hook_site:
        raise Rejected("site does not match hook")
    if site not in config.deployable:
        raise Rejected("unknown site")
    ci = config.deploy(site)
    _check(_TS, ts, "invalid ts")
    if abs(int(ts) - now) > config.max_skew:
        raise Rejected(f"stale or future request (ts={ts} now={now})")
    _check(_BRANCH, branch, "invalid branch")
    if ".." in branch:
        raise Rejected("invalid branch")
    # optional: only linked from the listing, and only to the site's own repo
    run_url = field(payload, "run_url")
    if run_url and not re.fullmatch(rf"https://github\.com/{re.escape(ci.repo)}{_RUN_ID}", run_url):
        raise Rejected("invalid run_url")

    if action in ("deploy", "announce", "abort"):
        if env not in protocol.ENVS:
            raise Rejected("invalid env")
        if env not in ci.envs:
            raise Rejected(f"env '{env}' not allowed for site '{site}'")
        prod_branches = ci.prod_branches
        if env == "prod" and prod_branches is not None and branch not in prod_branches:
            raise Rejected(f"branch '{branch}' may not deploy to prod (allowed: {', '.join(prod_branches)})")
        _check(_SHA, sha, "invalid sha")
        if action != "deploy":
            return config.slot_url(site, env, branch, sha)
        _check(_SHA256, field(payload, "sha256"), "invalid sha256")
        artifact_url = field(payload, "artifact_url")
        prefix = ci.artifact_url_prefix
        if not artifact_url.startswith(prefix):
            raise Rejected(f"artifact_url not allowed (must start with {prefix})")
        _check(_ARTIFACT_URL, artifact_url, "invalid artifact_url")
        # decoded once: %2e%2e is a dot segment too
        if ".." in urllib.parse.unquote(artifact_url):
            raise Rejected("invalid artifact_url")
        return config.slot_url(site, env, branch, sha)
    if action == "teardown":
        if env != "preview":
            raise Rejected("teardown only applies to previews")
        return ""
    raise Rejected("invalid action")


def save_pending(state: StateDir, id: str, raw: str) -> None:
    """Queues RAW for the worker. Creating the pending file is the replay gate: an id is accepted once."""
    if state.status_path(id).exists():
        raise Rejected("id already used")
    try:
        fd = os.open(state.pending_path(id), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise Rejected("id already used") from None
    with os.fdopen(fd, "w") as f:
        f.write(raw)


def claim_id(state: StateDir, id: str) -> None:
    """Takes ID by creating its job file exclusively, so that of two concurrent requests with it only one goes on."""
    try:
        os.close(os.open(state.job_path(id), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o640))
    except FileExistsError:
        raise Rejected("id already used") from None


def notice(config: Config, id: str, job: dict[str, str], url: str) -> dict[str, str]:
    """Records an announce (building in CI) or an abort (that build failed or was
    cancelled), then refreshes the listing. An abort only fails the announce of the same
    run that is still the newest job for its env/branch: a deploy that got further
    already has its own state."""
    state = config.state
    if state.status_path(id).exists():
        raise Rejected("id already used")
    if job["action"] == "abort":
        latest = index.latest_jobs(state.jobs()).get(index.job_key(job), {})
        same_run = all(latest.get(k) == job[k] for k in ("sha", "run_url"))
        if latest.get("action") != "announce" or not same_run:
            return {"id": id, "state": "ignored", "url": url}
    claim_id(state, id)
    state.write_job(id, **job, url=url)
    if job["action"] == "announce":
        state.write_status(id, "queued", "building in CI", url)
    else:
        state.write_status(id, "failure", "failed: build failed or was cancelled in CI", url)
    index.write(config)
    return {"id": id, "state": "queued" if job["action"] == "announce" else "failure", "url": url}


def detach_worker(config: Config, id: str) -> None:
    """Runs the worker in a forked session that outlives this process.

    The child must not keep webhook's stdout/stderr pipes open, or webhook
    would wait for the deploy to finish before answering.
    """
    if os.fork() != 0:
        return
    code = 1
    try:
        os.setsid()
        log = os.open(config.state.log_path(id), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o640)
        devnull = os.open(os.devnull, os.O_RDONLY)
        os.dup2(devnull, 0)
        os.dup2(log, 1)
        os.dup2(log, 2)
        sys.stdout = os.fdopen(1, "w", buffering=1)
        sys.stderr = os.fdopen(2, "w", buffering=1)
        from . import worker

        code = worker.run(config, id)
    finally:
        os._exit(code)


def handle(
    raw: str,
    hook_site: str,
    config: Config,
    now: int,
    spawn: Callable[[Config, str], None] = detach_worker,
) -> dict[str, str]:
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        raise Rejected("payload is not a JSON object") from None
    url = validate(payload, hook_site, config, now)
    id = field(payload, "id")
    job = {key: field(payload, key) for key in ("site", "action", "env", "branch", "sha", "run_url")}
    if job["action"] in ("announce", "abort"):
        return notice(config, id, job, url)
    save_pending(config.state, id, raw)
    config.state.write_job(id, **job, url=url)
    config.state.write_status(id, "queued", "queued", url)
    spawn(config, id)
    return {"id": id, "state": "queued", "url": url, "status_url": config.status_url(id)}


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: muelle-receive SITE", file=sys.stderr)
        return 2
    raw = os.environ.pop("MUELLE_PAYLOAD", "")
    try:
        if not raw:
            raise Rejected("no payload")
        response = handle(raw, args[0], Config.load(), int(time.time()))
    except Rejected as e:
        print(f"muelle: {e}", file=sys.stderr)
        return 1
    print(protocol.encode(response).decode())
    return 0
