+++
title = "muelle backups: stale/age and repository sizes come from the cache, not from the time of the read"
type = "bug"
origin = "bug-report"
created = 2026-12-11
github = 85
prs = [
    90,
]
closed = "implemented"
closed_at = 2026-12-11
+++

Two cases of `muelle backups` showing cached numbers as if they were current. Found while validating the first backups of a real host (v4.3.0). Neither loses data, but the first one weakens the "check the exit code" alerting that the guide recommends.

## 1. `stale` and `age_seconds` are frozen when the cache is written
`muelle backups` only reads `<stateDir>/backups/<site>.json`. `backup_inventory.collect` computes `age_seconds` and `stale` **at collection time**, and the cache is rewritten after each backup run and by `muelle-backups-inventory.timer` (daily). Between two refreshes `stale` cannot change.

If backups stop entirely (the timer does not fire, the host is down at the scheduled time and nothing catches up, the unit cannot start), the cache keeps saying `stale: false` until the next daily refresh, and then needs `staleAfterHours` to elapse on top. So the exit code can stay 0 for up to about a day longer than `staleAfterHours` promises.

Observed: right after the runs, `age_seconds` in the cache was 23 s, 75 s, 91 s... for archives that were 30 to 60 minutes old when `muelle backups` was read.

### Proposal
- Store the last archive's time in the cache (`last_time`, UTC ISO; it is already derivable from the archive name via `archive_time`).
- Compute `age_seconds` and `stale` in `show_backups` when reading, from `last_time` and `staleAfterHours`; keep the cached `stale` only for the `error` and "no archive" cases.
- Keep the JSON shape (the fields stay, computed at read time) so no payload or option changes.

## 2. Repository sizes and orphans are only refreshed by the daily timer or a full run
`_destinations.json` (repository size, orphaned archives) is written by `refresh_all`, which runs at the end of a full `muelle-backup run` and in the daily inventory unit. A per-site run (`muelle-backup@<site>`, as used for a first backup of each site) refreshes only that site's file. After backing up eight sites one by one, `_destinations.json` still showed the repository as it was after the first one (1.1 GB, real: about 30 GB), for up to a day.

### Proposal
Either refresh the destination stats at the end of a per-site run too (one `borg info` per destination, the same cost the run already pays for the site's own inventory), or say in `muelle backups` output that `destinations.generated_at` is the age of those numbers. The first is simpler and makes the two parts of the output consistent.

## Acceptance
- With a cache whose last archive is older than `staleAfterHours`, `muelle backups` exits 1 without a refresh in between (unit test with a fixed clock).
- A site whose cache was written fresh and whose last archive is recent still exits 0.
- After `muelle-backup@<site>`, `destinations.<name>.total_size` reflects the repository.

## Comments

### 2026-12-11T10:36:49Z

Part of [[041]], which fixes the cache contract (facts stored with timestamps, clock-dependent fields computed on read, a failed or missing refresh visible). The first PR of [[041]] implements this issue on top of the shared `cache.py`; the second half (repository stats refreshed after a per-site run) becomes per-destination keys there.
