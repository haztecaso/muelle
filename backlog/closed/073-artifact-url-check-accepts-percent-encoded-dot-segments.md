+++
title = "Artifact URL check accepts percent-encoded dot segments"
type = "bug"
origin = "explore"
created = 2026-12-23
labels = []
prs = []
closed = "implemented"
closed_at = 2026-12-23
+++

Split from [[046]] so that it can be fixed on its own. Capability: `deploy/deploy-protocol`.

- **`%2e%2e` passes the `..` check** (`src/muelle/receive.py`, `validate`): the artifact URL charset allows `%`, and the URL carries the bearer token. Check for `..` after decoding the percent escapes once.

Done when: a URL with `%2e%2e` (any case) under the allowed prefix is rejected as an invalid artifact URL, covered by a unit test, and the spec says so.
