+++
title = "Backup preview lifecycle: extend vs hard stop, records vs units, crashed starts, sweep race, job records"
type = "bug"
origin = "explore"
created = 2026-12-17
labels = []
prs = []
+++

Found while checking the specs against the code. Capabilities: `previews/backup-previews`, `operations/admin-cli`. The spec promises only what holds in the normal case; the following is not promised until fixed.

- **`extend` can shorten a preview** (`src/muelle/previewd.py:223`): it sets the expiry to `now + seconds` without `max(expiry, ...)`. Either use `max` or rename it (`set-lifetime`) and specify the choice. The spec states it as "set the expiry counted from now".
- **Hard stop versus extend**: `RuntimeMaxSec = maxTtl + 600` (`nix/modules/core/previews.nix:199`, `519`) counts from the unit start, but `extend` allows `now + maxTtl` at any age and the option says "from its start or its last extension" (`previews.nix:297`). A preview extended after an hour by 24 hours is killed at 24 h 10 min while its record says `ready`. Cap the new expiry at `created + maxTtl`, or drop `RuntimeMaxSec` and rely on the sweep. Add a test.
- **Records outlive their units**: after a reboot (`/run` is wiped, the target is wanted by nothing), after `RuntimeMaxSec` or a manual `systemctl stop`, the record stays `ready`, `list` shows it, and `start` answers `existing: true` (`previewd.py:157-162`). Compare with the active units in `up`, `list` and `sweep`.
- **A crashed start leaves a `starting` record that blocks its label** (`previewd.py:165-183`): only `BaseException` is handled, so SIGKILL, OOM, the helper's `RuntimeMaxSec=900` (`previews.nix:633`) or a power loss leave `starting`; `up` then says "is starting", it counts against `maxPreviews`, and the sweep treats it as known (`previewd.py:235-239`) until its own expiry. Let the sweep end `starting` records older than the start timeout.
- **`stop` of an unknown label answers `stopped: true`** (`previewd.py:188-210`). Answer what was found, or fail with "no such backup preview".
- **Sweep versus `up` race** (`previewd.py:235`, `240`, `163`): the sweep reads records, then lists directories, so an `up` that wrote its record and directories in between is seen as an orphan and torn down; the `maxPreviews` check is check-then-write too. Take a lock on the records directory in `up`, `down` and `sweep`.
- **Agent job records are never pruned** (`src/muelle/jobs.py`, `unfinished()` at `423-431`): each agent start re-reads every record, and replay protection depends on them. Prune with a tmpfiles `e` rule on `jobsDir` (replay is bounded by the skew window).
- **A job interrupted by an agent restart is marked failed** even if the separate root helper still finishes the start, so the preview can run while the job says "agent restarted".
- **Agent concurrency**: 4 workers (`agent.py`) while the helper allows 4 connections (`previewd`): slow starts (up to 10 minutes) block `list`, `extend` and `stop` queued behind them when `maxPreviews` exceeds the workers. Give short actions their own lane.
- **Limits come from the executor, not the main host**: with a remote executor the executor's own `maxTtlSeconds`, `maxPreviews`, `memoryMax` and PHP options apply (`settings.nix:99-105`), the main host's are unused; and nothing asserts `60 <= defaultTtlSeconds <= maxTtlSeconds` (`previews.nix:292-301`), so a default of 30 makes every plain start fail. Add the assertions and say so in the option descriptions.
- **Misleading refusals** for site names that break the label pattern ("not a wordpress archive of site", `preview.py:50-51`); see [[050]].

Related: [[043]], [[052]].
