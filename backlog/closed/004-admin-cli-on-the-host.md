+++
title = "Admin CLI on the host"
type = "idea"
origin = "manual"
created = 2026-11-04
labels = [
    "enhancement",
]
github = 14
prs = [
    29,
]
closed = "implemented"
closed_at = 2026-11-04
+++

An admin CLI on the host (`muelle`, installed to `environment.systemPackages` by the module) for operations that should not depend on CI being available. It reads the same `MUELLE_CONFIG`, takes the same locks as the worker and runs as the `muelle` user (or re-execs itself with `sudo -u muelle` / `systemd-run`).

## Use cases

- `muelle rollback <site> [--env prod] [--release <sha>]`: emergency rollback when GitHub Actions is down or the bad commit is still on `main` (shares the implementation with [[003]]).
- `muelle promote <site> [--from next --to prod]`: same as the hook action in [[003]].
- `muelle status [<site>]`: slots, which release `current` points to, release list with dates.
- `muelle releases <site> <env>`: list kept releases.
- `muelle prune [<site>]`: apply `keepReleases` / `keepPreviews` (and preview TTL) on demand.
- `muelle teardown <site> <branch>` / `muelle rm <site> <slot>`: remove previews by hand.
- `muelle index`: rebuild the listing (today `muelle-index`).
- `muelle log <id>` / `muelle jobs`: show recent jobs and their logs from `stateDir`.

## Notes

- Subcommands of one entry point, replacing the separate `muelle-index` script over time.
- Host actions should still write status files and refresh the index, so the listing reflects them.
