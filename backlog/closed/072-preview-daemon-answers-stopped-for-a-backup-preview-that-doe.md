+++
title = "Preview daemon answers stopped for a backup preview that does not exist"
type = "bug"
origin = "explore"
created = 2026-12-23
labels = []
prs = []
closed = "implemented"
closed_at = 2026-12-23
+++

Split from [[051]] so that it can be fixed on its own. Capability: `previews/backup-previews`.

- **`stop` of an unknown label answers `stopped: true`** (`src/muelle/previewd.py`, `down`): it removes what it finds, which may be nothing, and still says it stopped something. Answer `stopped: false` when there was neither a record nor leftovers, keeping the exit status 0 so that stopping twice stays harmless.

Done when: `stop` answers `stopped: false` for a label with nothing to remove and `true` otherwise, covered by a unit test, and the spec says so.
