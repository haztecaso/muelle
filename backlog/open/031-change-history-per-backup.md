+++
title = "Change history per backup"
type = "idea"
origin = "manual"
created = 2026-12-10
labels = [
    "roadmap",
]
github = 67
+++

## Context and goal

A **change history** per site, based on backups: next to the backup list, inspect visually and with metrics what changed between consecutive backups.

Blocked by [[021]] (done) and [[025]] (backfill of old archives also needs [[023]]).

## Initial proposal (to review)

- One timeline point per backup: inventory snapshot (versions), metrics (weight, Lighthouse, disk), screenshots and check results, diff with the previous point.
- Cheap capture: screenshots and metrics are taken **right after each backup, against prod** (equivalent state, no preview needed).
- Optional backfill for older archives by starting ephemeral environments from them.

## Open decisions

- Storage and retention of screenshots; aligned with backup retention?
- Which metrics/diffs are worth keeping per point.

## When starting this issue

- [ ] Refresh this issue's context with what the blocking issues actually resolved and implemented.
- [ ] Review ADR 0001 (decoupling): does this phase couple something new, or is it time to decouple something?
- [ ] Review `docs/src/explanation/host-contract.md` and update it with any new host assumption.
- [ ] Resolve the open decisions above (or record why they are deferred) before implementing.

## Comments

### 2026-12-10T17:43:58Z

**Context (decided while starting [[021]]): static sites and backups.** For static sites the source of truth is muelle's CI/CD. They get no muelle backups, and therefore no backup previews, no restore from backups and no backup-based rollback; their rollback/promote stays release-based ([[003]]). If static sites later get an accompanying filesystem (mounts with files that do not come from CI), those filesystems will need backups, and the backup-based features would then apply to that data.
