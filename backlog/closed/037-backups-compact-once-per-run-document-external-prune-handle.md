+++
title = "Backups: compact once per run, document external prune, handle orphaned archives"
type = "idea"
origin = "manual"
created = 2026-12-10
labels = [
    "roadmap",
]
github = 83
prs = [
    84,
]
closed = "implemented"
closed_at = 2026-12-11
+++

Follow-up of [[021]]. A review of how backups use borg (one shared repository per destination, `<kind>_<site>_<timestamp>` archives) found that the layout is sound but pruning has gaps. This issue fixes them.

## Findings

1. **`borg compact` runs once per site and destination.** `_archive` in `src/muelle/backup.py` calls `BorgStore.prune`, which prunes and then compacts, after every site. With N sites that is N compactions per run, and compact is the most expensive repository operation on a remote (it rewrites segments).
2. **`prune = "external"` is documented without the command.** `docs/src/guides/backups.md` only says to prune from a trusted machine. With a shared repository, `borg prune --keep-daily 7 <repo>` without `-a` applies the retention to the whole repository, not per site: it keeps 7 dailies in total and deletes the rest. The docs must give the exact per-site command (with the same glob muelle uses) and warn about this.
3. **Archives of removed sites are never pruned.** A site dropped from the configuration (or whose `backup.enable` is turned off) keeps its archives forever: prune only visits configured sites, and nothing lists or deletes the rest.
4. **Note, no change:** with `prune = "host"`, pruning runs only after a successful `create`. That is intended: a site that fails for weeks does not lose old archives, at the cost of keeping them past the retention until a backup succeeds again.

## Plan

- [ ] Compact once per destination at the end of a run (after the last site), not once per site. `BackupStore.prune` stops compacting; add `BackupStore.compact`. A single-site run (`muelle-backup@<site>`) compacts after its own prune.
- [ ] Document external pruning: per-site `borg prune -a '<glob>'` commands, a warning about omitting `-a`, and compact as a separate step for append-only keys (see the caveat in [[021]], round 2). Update `host-contract.md` if the page needs it.
- [ ] Orphaned archives: `muelle backups` reports archives that match the muelle naming but belong to no configured backed-up site (per destination), and a command removes them (explicit site name or `--all-orphans`, with a dry run), pruning is not applied to them automatically. Decide with the maintainer before implementing: the command's name and whether a retention should apply to orphans.
- [ ] Tests for each point; docs; entry in `docs/src/guides/upgrading.md` only if an option or output format changes.

## Not in scope

A periodic `borg check` and per-site repositories (rejected in [[021]], round 2) are not part of this issue.

## Comments

### 2026-12-11T00:24:12Z

PR #84 departs from the plan: compact runs every N days (`compactEveryDays`, default 7) instead of once per run, and orphan deletion is the template unit `muelle-backup-orphan@<kind>_<site>` with no dry run (the inventory listing is the preview). Orphans are reported in `muelle backups` and never deleted or pruned automatically.
