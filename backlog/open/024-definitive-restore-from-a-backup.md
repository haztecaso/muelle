+++
title = "Definitive restore from a backup"
type = "idea"
origin = "manual"
created = 2026-12-10
labels = [
    "roadmap",
]
github = 60
+++

## Context and goal

**Definitive restore** of a site to a previous backup, on the main host, started from the CLI or the UI (the backup preview's "restore" link leads here). Delicate: files and database, possibly large sites, limited host resources.

Blocked by [[021]] and [[017]] (both done).

## Initial proposal (to review)

1. Safety backup right now.
2. `wp maintenance-mode activate`.
3. Extract the archive (on the executor if available) and `rsync` into a staging dir on the same filesystem as the root.
4. Swap directories with `mv`, `wp db import`.
5. Purge the page cache, deactivate maintenance mode, refresh inventory, run checks.

On failure, go back to the safety backup. Double confirmation in the UI, audit log.

Optional: split the root into immutable code (`releases/` + `current` symlink) and persistent `uploads`, for an atomic swap.

## Open decisions

- Partial restores (DB only, files only, uploads only)?
- Where extraction happens with and without an executor; disk space checks before starting.
- Downtime budget; is maintenance mode acceptable for every site?
- Keep the stack-components goal in mind (DB restore separable from WordPress logic).

## When starting this issue

- [ ] Refresh this issue's context with what the blocking issues actually resolved and implemented.
- [ ] Review ADR 0001 (decoupling): does this phase couple something new, or is it time to decouple something?
- [ ] Review `docs/src/explanation/host-contract.md` and update it with any new host assumption.
- [ ] Resolve the open decisions above (or record why they are deferred) before implementing.

## Comments

### 2026-12-10T17:43:57Z

**Context (decided while starting [[021]]): static sites and backups.** For static sites the source of truth is muelle's CI/CD. They get no muelle backups, and therefore no backup previews, no restore from backups and no backup-based rollback; their rollback/promote stays release-based ([[003]]). If static sites later get an accompanying filesystem (mounts with files that do not come from CI), those filesystems will need backups, and the backup-based features would then apply to that data.

### 2026-12-10T20:52:59Z

**Departures from the first proposal (decided while planning the implementation of [[021]]):**

- `BackupStore` implements `create`, `list`, `info` and `prune` first. `mount` and `extract` arrive with this issue's consumer (restore / previews), where they get their first user; this issue should add them to the port.
