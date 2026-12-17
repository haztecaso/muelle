+++
title = "Generic failure messages on the public /status endpoint"
type = "idea"
origin = "manual"
created = 2026-11-04
labels = [
    "enhancement",
]
github = 21
prs = [
    24,
]
closed = "implemented"
closed_at = 2026-11-04
+++

`/status/<id>` is unauthenticated (CI polls it). When a job fails with an unexpected exception, the worker writes `{type}: {e}` into the status file (`src/muelle/worker.py:177`), which can include host paths or other internals. The 32-bit nonce in the id makes guessing ids impractical, but that is obscurity, not access control.

## Proposal

- Keep the known, user-facing errors (`DeployError`, `DownloadError`, `ArchiveError`, `Terminated`) as they are: they are written for CI.
- For anything else, write a generic `failed: internal error (see host log <id>)` to the status file and keep the full message (and traceback) in `<stateDir>/log/<id>.log`.

## Related

Small hardening item, like refusing non-https endpoints in the client ([[009]]).
