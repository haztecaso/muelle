+++
title = "Expire preview environments after a TTL"
type = "idea"
origin = "manual"
created = 2026-11-04
labels = [
    "enhancement",
]
github = 16
prs = [
    25,
]
closed = "implemented"
closed_at = 2026-11-04
+++

Previews are only pruned by count (`keepPreviews`, oldest first, at deploy time). A site with little activity keeps stale previews forever, and branches deleted without a `teardown` run leave their slots behind.

## Proposal

- `previewTtl` (global default, overridable per site), e.g. `"14d"`, null to disable.
- A systemd timer (`muelle-prune.timer`, daily) removes preview slots whose last deploy is older than the TTL, then refreshes the index.
- Same lock as the worker, so it does not race a deploy to the same slot.
- Optionally also applies to `next`? Probably not by default.

## Related

- The pruning logic could be shared with `muelle prune` in the host CLI ([[004]]).
- The index could show when each preview expires.
