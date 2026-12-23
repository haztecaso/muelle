+++
title = "A failed backup can leave no run record"
type = "bug"
origin = "explore"
created = 2026-12-17
labels = []
prs = []
closed = "implemented"
closed_at = 2026-12-23
+++

Split from [[048]] so that it can be fixed on its own. Capability: `backups/site-backups`.

- **A failed backup can leave no run record** (`src/muelle/backup.py:122`, `145`, `157`, `192-201`). The docstring of `run_site` says it never raises for a failed backup, but only `HelperError` is caught. A `json.JSONDecodeError` or `KeyError` from the borg store (`store.py:71`) or any other error from the archive step propagates: maintenance mode is still switched off and the dump removed (`finally`), but the record is not written. `muelle backups` then keeps showing the previous successful `last_run`, so the failure is invisible. Fix: write the record in a `finally`, or catch `Exception` and record it. Add a test that runs `run()` with a failing site (today it is only run with a patched `run_site`).

Done when: any exception of a site's backup run leaves a failed run record (the dump removal and maintenance switch-off already happen in `finally`), covered by a unit test.
