+++
title = "Delete dead Python code that nothing reads"
type = "task"
origin = "explore"
created = 2026-12-17
labels = []
prs = []
closed = "implemented"
closed_at = 2026-12-23
+++

Split from [[060]] so that it can be done on its own. Internal only, no change of behaviour.

Delete the code that nothing reads: `preview.quoted()` (`src/muelle/preview.py`), `preview.STATES`, `jobs.JobState` (`src/muelle/jobs.py`), `protocol.Action` (never imported), `inventory.path()` (`src/muelle/inventory.py`) and the second `SERVE_TIMEOUT` in `src/muelle/previewd.py`.

Done when: the names are gone, `grep` finds no use, and the unit and property tests still pass.
