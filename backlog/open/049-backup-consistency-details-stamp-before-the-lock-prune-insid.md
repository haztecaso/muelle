+++
title = "Backup consistency details: stamp before the lock, prune inside maintenance, orphan delete exit code, orphan definition"
type = "bug"
origin = "explore"
created = 2026-12-17
labels = []
prs = []
+++

Found while checking the specs against the code. Capability: `backups/site-backups`. Not promised by the specs until fixed or decided.

- **The archive name is stamped before the lock wait** (`src/muelle/backup.py:127` vs `132`). A run that waits for another run gets a stamp from before the wait, so the name, and the age and staleness derived from it (`backup_inventory.py:421`, `528`), are older than the data by the wait. Compute the name inside the lock.
- **In mode `full` the prune (a delete) runs inside maintenance mode** (`backup.py:104-107`, `140-144`), so the outage includes the deletes. Create inside the bracket and prune after `maintenance off`.
- **A failed `maintenance off` after the dump aborts the whole backup** (`backup.py:141`, `145`): no archive is made, only an error saying maintenance may still be on. Decide whether that is intended; if not, record it and still archive.
- **Files and database share a moment only in mode `full`**: in `dump` (the default) and `off` the files are archived after maintenance mode ends. The spec says so; consider whether `dump` should keep the site in maintenance mode, or whether the db.sql inside the archive (at its absolute spool path, not at the top) should be documented.
- The exit code of `muelle-backup orphan` for a key that is not an orphan moved to [[067]].
- **Orphan definition**: the code (`backup_inventory.py`, via `config.backed_up`) calls an archive an orphan when its site has no backup on the host, including a site that still exists with `backup.enable = false`; the glossary says "a site that no longer exists". Decide which is meant, and then fix the glossary or the code. Turning backup off for a site makes its archives deletable by the orphan unit, which may surprise.
- **`muelle jobs <site>` and multi-site prune**: see [[050]].
- **Locks are per site over all destinations** and released between sites, so a manual run interleaves between the sites of a scheduled run; inventory refresh and compaction take their locks separately (`backup.py:240`). Probably fine, document or tighten.

Related: [[035]], [[040]], [[043]].

## Comments

### 2026-12-25T21:32:54Z

backups-and-previews-fixes, phase 1: the archive name is taken inside the lock, prune runs after maintenance mode is off (all modes), and the locks are documented. A failed `maintenance off` after the dump no longer loses the archive: it is recorded, the run fails and the files are archived anyway. The orphan bullet is not a bug: glossary, spec and code already say that a site with backup turned off is an orphan. Still open: the files and the database dump are not taken at the same moment in mode `dump`.
