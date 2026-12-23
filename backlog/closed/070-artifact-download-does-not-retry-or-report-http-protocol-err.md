+++
title = "Artifact download does not retry or report HTTP protocol errors"
type = "bug"
origin = "explore"
created = 2026-12-23
labels = []
prs = []
closed = "implemented"
closed_at = 2026-12-23
+++

Split from [[045]] so that it can be fixed on its own. Capability: `deploy/artifact-deployment`.

- **Download retry misses `http.client.HTTPException`** (`src/muelle/download.py`): an `IncompleteRead` on a truncated body or a `BadStatusLine` is not an `OSError`, so it escapes as "internal error" and is not retried. Treat it like the other transport errors: retry, then `DownloadError`.

Done when: a protocol error is retried like a connection error and ends as a `DownloadError`, covered by a unit test.
