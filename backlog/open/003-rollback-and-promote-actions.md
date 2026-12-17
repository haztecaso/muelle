+++
title = "Rollback and promote actions"
type = "idea"
origin = "manual"
created = 2026-11-04
labels = [
    "enhancement",
]
github = 13
+++

Releases are already kept per slot (`keepReleases`, `<baseDir>/<site>/<slot>/releases/<sha>`), but there is no way to go back to one or to move a release between environments.

## Rollback

New hook action `rollback` (`env`, optional `release` sha; default: previous release). The worker flips `current` to that release and reports status as usual. Pruning must not remove the release `current` points to.

## Promote

New hook action `promote` (`from: next`, `to: prod`, optional sha; default: what `next/current` points to). The worker hard-links the release into `prod/releases/<sha>` (same filesystem, no copy) and flips `prod/current`. The artifact tested on `next` is exactly what reaches prod, without a rebuild or a new artifact download.

Client side: new `action` values for the composite action / `muelle-client`, so a `workflow_dispatch` workflow can roll back or promote.

## Relation to [[002]]

These actions are only as trustworthy as the request authentication. With OIDC ([[002]]) the host can restrict them by verified claims, e.g. only `workflow_dispatch` runs of a given workflow, or only from `main`, instead of trusting any holder of the site secret.

A host CLI covering the same operations without going through CI is tracked in [[004]].

## Comments

### 2026-11-04T22:30:42Z

Groundwork from the admin CLI ([[004]], PRs #29 and #32) that this can build on:

- **Pruning already protects `current`**: `prune.prune` (shared by `muelle-prune.timer` and `muelle prune`) keeps `keepReleases` per slot and never removes the release `current` points to (`worker.current_release`). After a rollback to an older release it stays. The worker's own prune after a deploy protects the deployed sha. A rollback should go through the same rule, so pruning right after a rollback cannot remove the release it just flipped to.
- **One implementation, two front ends**: write `rollback(config, site, env, release)` and `promote(config, site, src, dst, release)` once in the worker, called under `config.state.lock(site)`. Then:
  - hook actions: new `action` values in `protocol` (+ payload builders), `receive.validate`, `worker.process`, `muelle-client` and `action.yml` inputs (`release`, `from`/`to`);
  - CLI: `muelle rollback <site> [--env prod] [--release <sha>]` and `muelle promote <site> [--from next --to prod] [--release <sha>]`, wrapped in `cli.host_job(...)` like `teardown`/`rm`, so they get a `host-...` status file, log and job file and refresh the listing.
- **Listing release choices**: `muelle releases <site> <slot>` already prints kept releases with `*` on the current one, which covers picking the release to roll back to.
- **Branch policy ([[005]])**: `prodBranches` is checked in `receive.validate` for `deploy` to prod. For a hook `promote` to prod, decide whether the check applies to the branch of the request or the branch the `next` release was deployed from (`next/meta.json`). Probably the latter, since that's the content reaching prod. Host-side CLI actions are not subject to it (local access is trusted), which the docs should say.
- **Job metadata (PR #32)**: `state.write_job` should record `action=rollback|promote` and the release sha, so `muelle jobs` shows them.
- **Promote via hard links**: `prod/releases/<sha>` can be created with `os.link` per file (or `shutil.copytree(..., copy_function=os.link)`), since `baseDir` is one filesystem. `archive._normalize_modes` already ran on the source, so modes are fine.

### 2026-12-10T17:44:00Z

**Context (decided while starting [[021]]): static sites and backups.** For static sites the source of truth is muelle's CI/CD. They get no muelle backups, and therefore no backup previews, no restore from backups and no backup-based rollback; their rollback/promote stays release-based ([[003]]). If static sites later get an accompanying filesystem (mounts with files that do not come from CI), those filesystems will need backups, and the backup-based features would then apply to that data.
