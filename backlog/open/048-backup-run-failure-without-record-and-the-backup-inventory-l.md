+++
title = "Backup run failure without record, and the backup inventory losing data"
type = "bug"
origin = "explore"
created = 2026-12-17
labels = []
prs = []
+++

Found while checking the specs against the code. Capabilities: `backups/site-backups`, `operations/admin-cli`. The behaviour below is not promised by the specs until fixed or decided.

- The missing run record after an unexpected error moved to [[065]].
- **A destination that cannot be read replaces its last good facts** (`src/muelle/backup_inventory.py:466-467`, `475-478`). `_destination` turns a `BorgError` into `{"error": ...}` inside a refresh that counts as successful, so `generated_at` advances, `cache.error` stays null and the previous archive count, last archive and sizes are lost. This contradicts the cache contract (failed refresh keeps the last good value, see [[041]]). Fix: let it raise and keep a per-destination last good value, or store the error next to the previous facts.
- **Repository sizes lag one run behind**: `refresh_repositories` runs before `_compact` (`backup.py:208`, `211`), so the sizes shown never include the effect of the compaction until the next daily refresh. Refresh after compacting.
- **Orphans are refreshed only with the repositories**: if `repo_info` raises, the orphan list is not refreshed either (`backup_inventory.py:481-488`) and can lag by a day.
- **A corrupt `_compact.json` stamp** raises `ValueError` at `backup.py:242`, counts as a failure on every run and is never rewritten. Treat an unparsable stamp as "never compacted".
- **A leftover dump is invisible**: `suppress(HelperError)` on `cleanup` (`backup.py:153`) hides a `db.sql` that stays in the dump directory after a failed removal. Record it in the run (`cleanup_error`) and fail the run or at least log it.

Spec impact: the spec says only what holds today (a destination that cannot be read is shown with an `error`; a failed repository refresh keeps the previous sizes). Related: [[040]], [[043]].
