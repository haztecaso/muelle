+++
title = "Retire coarse whole-host backups of muelle sites"
type = "idea"
origin = "manual"
created = 2026-12-10
labels = ["roadmap"]
github = 76
+++

## Context and goal

[[021]] adds muelle-managed, per-site backups (WordPress first: files + database in one archive per site). The goal is that muelle is the only place that defines and runs the backups of the sites it manages. Until the new backups are validated, operators keep their existing coarse backups (e.g. a borg job over the whole web root, `services.mysqlBackup` dumps of the sites' databases) running in parallel.

Blocked by [[021]] (done; its first restore validation moved to [[023]]).

## Proposal

- After [[021]] ships, run both systems in parallel for a validation period: muelle's backups must run on schedule, show up in the backup inventory, and be restorable (manual restore test at least; [[024]] when available).
- Then retire the coarse backups for muelle sites:
  - muelle: remove the deprecated `services.mysqlBackup` registration of WordPress databases (v5, see [[032]] "Expected majors").
  - `docs/src/guides/upgrading.md` / a migration guide: how an operator narrows or removes whole-web-root jobs (exclude muelle's paths, keep only what muelle does not manage), and turns off `services.mysqlBackup` if no other databases remain.
- Static sites are not backed up by muelle (CI/CD is their source of truth); whatever an operator keeps for them is the operator's.

## When starting this issue

- [ ] Check muelle backups have run successfully for the agreed validation period and at least one restore was tested (the first preview of [[023]] counts, or [[024]] when available).
- [ ] Resolve with the maintainer which coarse backups go away and when.

## Comments

### 2026-12-10T17:44:01Z

**Context (decided while starting [[021]]): static sites and backups.** For static sites the source of truth is muelle's CI/CD. They get no muelle backups, and therefore no backup previews, no restore from backups and no backup-based rollback; their rollback/promote stays release-based ([[003]]). If static sites later get an accompanying filesystem (mounts with files that do not come from CI), those filesystems will need backups, and the backup-based features would then apply to that data.

### 2026-12-10T20:02:13Z

#### To review when starting: what the new backups do not cover

muelle's backups cover the sites muelle manages. Once the coarse backups are retired, whatever they covered and muelle does not will have **no backup**, so before retiring them:

- **WordPress installations present on disk but not declared in muelle** (disabled, old or development copies). Decide per installation: declare it in muelle, back it up by another means, or drop it.
- **Everything else under the web root** that muelle does not manage: other sites (hand-written vhosts, apps, legacy copies, tools), their databases, and loose files. List the directories of the web root, tick off the ones muelle covers, and decide the rest: keep a narrowed operator backup for them, move them under muelle (a new kind or the future filesystems of static sites), or accept losing them.
- **Static sites' own files** (the muelle base dir): they are not backed up by muelle (their source of truth is CI), so a coarse backup that included them stops doing so.
- Data outside the web root that no backup covers today (state directories of muelle itself, other databases) is not a regression of this issue, but is worth listing while at it.

Result to record in the migration guide: a checklist for operators to compare "what the old backups saved" with "what muelle saves", and a narrowed operator job for the difference.

Also from [[021]]: the restore test with the default excludes (notably regenerable image copies) must pass before the validation period counts as done.

### 2026-12-10T20:34:20Z

#### Decisions taken in [[021]] that shape this issue

- Static sites are not backed up by muelle; muelle never edits an operator's backup jobs. Retiring the coarse backups is the operator's own change, guided by the migration guide.
- **`services.mysqlBackup` registration:** [[021]] adds `services.muelle.wordpress.registerMysqlBackup` (default `true`, so nothing changes on upgrade). It warns when it is `true` and `services.mysqlBackup.enable` is `true`. This issue is the moment to set it to `false` and, if no other databases remain, to turn `mysqlBackup` off. v5 removes the option with `lib.mkRemovedOptionModule` and drops the registration from the host contract.
- Prune per destination is `host` or `external`; an operator moving to append-only keys does it per destination, independently of this retirement.
- Muelle's backups are shared-repo, per-site archives (`wordpress-<site>-<timestamp>`) with `muelle backups [site]` for the inventory and `stale` after `staleAfterHours` (default 36); use them to judge the validation period.
- Default excludes (regenerable caches, other backup plugins' archives, image conversion copies) apply: what the coarse backups saved and muelle's do not is partly intentional, so the "what the old backups saved vs what muelle saves" comparison must account for them.

### 2026-12-17T09:34:39Z

Note from the baseline specs: `registerMysqlBackup` is specified as deprecated registration with the host's `services.mysqlBackup`. Also an archive whose site has `backup.enable = false` currently counts as an orphan (see [[049]]).
