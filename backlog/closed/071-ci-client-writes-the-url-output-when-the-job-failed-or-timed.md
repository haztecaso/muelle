+++
title = "CI client writes the url output when the job failed or timed out"
type = "bug"
origin = "explore"
created = 2026-12-23
labels = []
prs = []
closed = "implemented"
closed_at = 2026-12-23
+++

Split from [[047]] so that it can be fixed on its own. Capability: `deploy/ci-action`.

- **The `url` output is written even when the job failed or timed out** (`src/muelle/client.py`, `run`), so it holds a URL that serves nothing. Write it only on success.

Done when: the output `url` is written only when the job succeeded, covered by a unit test, and the spec says so.
