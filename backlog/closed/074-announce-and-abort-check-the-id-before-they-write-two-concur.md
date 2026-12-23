+++
title = "Announce and abort check the id before they write: two concurrent requests can both pass"
type = "bug"
origin = "explore"
created = 2026-12-23
labels = []
prs = []
closed = "implemented"
closed_at = 2026-12-23
+++

Split from [[046]] so that it can be fixed on its own. Capability: `deploy/deploy-protocol`.

- **`notice()` id gate is check-then-write** (`src/muelle/receive.py`), unlike `save_pending()` (`O_EXCL`): two concurrent announces with one id can both pass. Claim the id by creating its job file exclusively before writing anything.

Done when: a second announce or abort with an id already claimed is rejected with "id already used" even if the status file does not exist yet, covered by a unit test.
