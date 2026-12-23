+++
name = "backups-and-previews-fixes"
description = "Fix the backup run, the backup inventory, the site helper limits and group, and the lifecycle, transport, confinement and isolation of backup previews."
created_at = "2026-12-23T09:53:35Z"
backlog = [48, 51, 52] # 049 and 053 stay open: each phase that fixes a bullet comments on the item

[created_by]
tool = "Claude Code"

[created_by.model]
name = "Claude Sonnet"
version = "5.5"
reasoning_effort = "medium"
+++

# Backups and backup previews fixes

## Goal

A backup run names, prunes and records what it did correctly, the inventory never loses the last good facts, and a dump that takes longer than two minutes is no longer killed. A backup preview ends when it should, never outlives its record or the other way round, cannot be mistaken for a leftover while it starts, and cannot reach another preview, while the backup user stops sharing a group with the agent and the root helper.

## Decisions

**Verified in the code before planning** (items dated 2026-12-17, bullets re-read against `main`):

- A dump over `siteHelper.timeoutSec` is killed. Confirmed by reading: the per-request service has `RuntimeMaxSec = timeoutSec` (default 120, nothing overrides it for WordPress), while `DUMP_TIMEOUT` is 3600 in `wordpress.py`, so systemd wins; the `finally` of `dump_action` never runs, which leaves `db.sql.tmp`. `docs/src/explanation/host-contract.md` already says so. Phase 3 opens with a VM subtest that shows it (a dump that outlives a short `timeoutSec`), then fixes it.
- Writes into the site files of a backup preview fail. Confirmed by reading, not by running: `ReadWritePaths` holds only `${run}/%i` and `${scratch}/%i/db`, and `ProtectSystem=strict` makes the overlay mount `merged` read-only in the unit's namespace. The 052 item names the wrong path: the path that matters is `${scratch}/%i/merged`, the mount the PHP writes through, not `upper`. Phase 8 opens with a VM subtest that shows `EROFS` from inside the PHP unit's namespace. What to do about it needs the maintainer (see below).
- Still true and in scope: the five bullets of 048 that remain after 065, the four of 049 requested, the bullets of 051, 052 and 053 requested. Nothing else was found fixed in the code; the bullets already split out and closed (the missing run record in 065, the exit status of `orphan` in 067, the answer of `stop` for an unknown label in 072) were never in scope. The `defaultTtlSeconds` assertion is one bullet in both 051 and 053.
- Left out of 052: the security headers of the backup preview vhosts belong to another change. A comment on 033 carries the bullet (last task), so closing 052 loses nothing. 048 is fully resolved by phases 1 and 2.

**Backups** (phases 1 and 2)

- The archive name is taken inside the lock, once. Prune moves out of the maintenance bracket for every mode, after all destinations are written (instead of only for `full`: one rule, same result for `dump` and `off`). A failed `maintenance off` is left as today: it is the open decision of 049.
- A dump that cannot be removed fails the run and is recorded as `cleanup_error` (instead of only logging it: a plain-text database copy left in a spool is the case the run exists to prevent).
- An unparsable compaction stamp counts as never compacted and is rewritten after the next compaction.
- The repository refresh moves after compaction in `run`.
- A destination that cannot be read keeps the facts of its last good read next to its `error` (the cache contract of 041, per destination), still stale. `refresh` reads the previous value and hands it to `collect` (instead of a new `Cache` API: one caller).
- Orphans get their own cache next to the repository sizes, so that one failing does not hold the other back. `muelle backups` gains `orphans_cache` per destination, additive; the admin CLI spec is not touched.
- Locks stay as they are and are documented in the spec (per site over all destinations, released between sites; compaction and inventory take their own).

**Site helper** (phases 3 and 4)

- `dump` gets its own limit, `siteHelper.dumpTimeoutSec` (default 3600), and the helper enforces the budget of each action itself with an alarm that raises, so the `finally` of the dump runs and the caller gets a timeout message. `RuntimeMaxSec` of a backed-up site's helper becomes the longest budget plus 30 s and stays the backstop (instead of deriving the wp-cli timeouts from the remaining time, which would leave the six calls of an inventory unbounded by one number). Both numbers reach the Python side through the config JSON.
- The site helper sockets get the group `muelle-site`, which holds `muelle` and `muelle-backup`; `muelle-backup` leaves `muelle`. No option changes name or goes away, so there is no `mkRemovedOptionModule`: the migration note is in the host contract guide (operators who put their own users in `muelle` to reach a helper add them to `muelle-site`).

**Backup previews** (phases 5 to 9)

- `extend` keeps its name and never shortens (`max` of the current expiry and now plus the duration) and stops at `created + maxTtl`, so `RuntimeMaxSec = maxTtl + 600` remains a correct backstop (instead of `set-lifetime`, a breaking rename, or of dropping `RuntimeMaxSec`, which leaves the sweep alone against a hung timer).
- A record is running only if its target is active. `list`, `up`, `extend` and `sweep` ask systemd (`running_labels`); `sweep` ends the records whose target is gone.
- The sweep ends `starting` records older than 15 minutes (the helper's own `RuntimeMaxSec` is 900 s).
- One lock file in the scratch directory serialises the decisions of `up` (existing, maximum, record and directories written), of `down` and of each teardown the sweep does, which re-reads the record under the lock. `up` does not hold it while it waits for the units.
- On an agent restart, a `preview.start` job asks the helper for the backup preview and is recorded as succeeded when it is `ready`, failed as `agent restarted` otherwise (instead of leaving it `running`: nothing would ever finish it).
- Agent jobs have two lanes: starts use `workers`, stop, extend and list a lane of two. The helper's `MaxConnections` becomes `workers + 2`.
- Job records and logs are pruned by a tmpfiles `e` rule, after 7 days, or twice the allowed skew if longer.
- The main host's `defaultTtlSeconds` is asserted between 60 and `maxTtlSeconds` on any host with `previews.enable` or `agent.previews.enable`; the descriptions say which host's value applies. There is no cross-host check.
- `insecureTransport` stays about the job API. An address executor used by previews needs `certFile`, `keyFile` and `serverCertFile` always, asserted on the main host (instead of an insecure data plane); the null interpolation is guarded.
- `X-Muelle-Origin` is hidden from the visitor with `proxy_hide_header` on the main host. The `sub_filter` reads the upstream value, which is unaffected.
- The store and overlay units get `MemoryMax`, no network where nothing needs it (the overlay always, the store when every destination is a local path), address-family, personality and real-time restrictions. No `ProtectSystem` or `PrivateTmp`: they mount in the host's namespace.
- The preview daemon names a site whose name cannot be a host name instead of blaming the archive (only `label_for`: the other refusals of `preview_cmd` stay with 050).
- One preview user per running backup preview, `muelle-preview-<n>` for `n` up to `maxPreviews`, picked by the daemon and recorded. The step process starts as root with only `CAP_SETUID` and `CAP_SETGID` in its bounding set and drops to that user before it executes the service (instead of a drop-in per instance, which needs a `daemon-reload` per start). This is the largest and least certain phase, the last one, and can be cut without touching the others (the spec requirement is then kept as it is today).
- The CI action (`action.yml`, `muelle.client`, `muelle.protocol`) is unchanged; the payload and the agent protocol do not change.
- New host assumptions, stated in the spec deltas: the names `muelle-site` and `muelle-preview-<n>` are free (reserved for `appName` too), and the limits of backup previews are those of the executor host.
- Out of scope: the orphan definition and the failed `maintenance off` after the dump (049, open for the maintainer); the rest of 049 (dump and files in one moment), 053 and 050; 045, 046, 057, 058, 075, 060 and 059; security headers of the preview vhosts (033).

## Phases

### Phase 1: The backup run

A run names its archive after the wait, prunes outside the maintenance bracket, tells when it could not remove the dump, treats a corrupt compaction stamp as "never", and shows the repository size after compaction.

**Contracts**

```python
# muelle.backup (application services)
def run_site(config, name, stores, request=helper.request, now=_now) -> dict[str, Any]
    # record gains "cleanup_error": str | None; "ok" is false when it is set
def run(config, stores, only=None) -> int   # refresh_repositories after _compact
def _compacted(config) -> dict[str, str]    # only entries that are strings
```

**Tests**

- `tests/unit/test_backup.py` (`run_site` with a fake store and helper): the name carries the time taken after the lock is acquired (a lock held by a thread, clock advanced); with mode `full` the calls are `on`, dump, creates, `off`, prunes, `cleanup`, and in `dump` and `off` the prunes come after the creates; `cleanup` failing sets `cleanup_error`, `ok` false and the helper's other calls still happen; a prune error still does not fail a destination.
- `tests/unit/test_backup.py` (`_compact`): a stamp that is not a time, a non-string, and a file that is not an object all compact and rewrite; `run` calls `refresh_repositories` after `_compact` (call order).

- [ ] Edit `src/muelle/backup.py`: move `archive_name` inside `locked`; split `_archive` into create and prune and prune after the maintenance bracket; keep `cleanup`'s error in the record (`cleanup_error`), include it in `ok` and print it; validate the stamp in `_compacted`/`_compact`; call `refresh_repositories` after `_compact`. Keep the handling of a failed `maintenance off` as it is.
- [ ] Update the tests above, copying the fakes of the existing `run_site` tests.
- [ ] Update the module docstring of `backup.py` (lock scope, order) and `docs/src/guides` if it describes the order of a run.
- [ ] Comment on backlog item 049 (`scripts/backlog comment 049`): stamp before the lock, prune inside maintenance and the locks are done; the orphan definition, the failed `maintenance off` and the files and database moment in `dump` remain open.
- [ ] Run `scripts/check run` (the checks the changed files require, up to tier 1) and check the phase's behaviour. Fix issues if any.

### Phase 2: The backup inventory keeps what it knew

A destination that cannot be read shows its last good facts with the error, and the orphans are refreshed apart from the repository sizes.

**Contracts**

```python
# muelle.backup_inventory
ORPHANS = Spec("backups/orphans", MAX_AGE, "muelle-backup", lock_dir="backups/locks")
def collect(config, name, stores, previous: dict[str, Any] | None = None) -> dict[str, Any]
    # destinations[d] = last good facts | {"error": str}; with previous facts: {**facts, "error": str}
def refresh_repositories(config, stores, clock=utcnow) -> bool   # sizes and orphans, two caches
def read_repositories(config, now=None) -> dict[str, Any]
    # destinations[d] = {total_size, deduplicated_size, orphans, cache, orphans_cache}
```

```json
// muelle backups, destinations[d] (additive)
{"total_size": 0, "deduplicated_size": 0, "orphans": {}, "cache": {}, "orphans_cache": {}}
```

**Tests**

- `tests/unit/test_backup_inventory.py`: `BorgError` after a good refresh keeps `archives`, `last`, `last_time`, `size` and adds `error`, and the view is stale with an age; the first refresh failing has the error and no facts; the other destination is unaffected.
- `tests/unit/test_backup_inventory.py`: `repo_info` failing still refreshes the orphans and keeps the old sizes with the error in `cache`; `list` failing keeps the old orphans with the error in `orphans_cache`; `refresh_all` drops both caches of a removed destination (`gc`).
- `tests/unit/test_cli.py`: `muelle backups` prints `orphans_cache` and exits 0 for a repository error alone.

- [ ] Edit `src/muelle/backup_inventory.py`: pass the previous value into `collect`, keep facts in `_destination`'s error path, split `_repository` into sizes and orphans, add the `ORPHANS` cache to `refresh_repositories`, `read_repositories` and `refresh_all`'s `gc`. Copy the pattern of `REPOSITORIES`.
- [ ] Update the tests above and the module docstring.
- [ ] Run `scripts/check run` (the checks the changed files require, up to tier 1) and check the phase's behaviour. Fix issues if any.

### Phase 3: A dump may take as long as its limit

A database dump of a backed-up site runs up to `dumpTimeoutSec`; every other helper request is still bound by `timeoutSec`; a request that runs out of time is stopped by the helper, which cleans up and answers a timeout.

**Contracts**

```nix
# options.services.muelle.siteHelper
dumpTimeoutSec = mkOption { type = types.ints.positive; default = 3600; };
# helper RuntimeMaxSec = max timeoutSec (dumpTimeoutSec if the site has backups) + 30
# assertion: dumpTimeoutSec >= timeoutSec
```

```python
# muelle.config / muelle.helper
# config JSON: "site_helper": {"timeout_sec": int, "dump_timeout_sec": int}
def budget(action: str, config: Config) -> int          # dump_timeout_sec for "dump", else timeout_sec
# helper.serve arms signal.alarm(budget); the handler raises ActionError("timed out after N s")
# wordpress.cleanup also removes db.sql.tmp
```

**Tests**

- `tests/unit/test_helper.py`: an action that sleeps past a budget of 1 s answers `{"ok": false, "error": "... timed out ..."}` and its `finally` ran; `dump` gets the dump budget.
- `tests/unit/test_wordpress.py`: `cleanup` removes `db.sql.tmp`.
- `tests/eval.nix` and `tests/config-parity.nix`: `RuntimeMaxSec` is 150 for a site without backups and 3630 with; the config JSON carries both numbers; the assertion fires for `dumpTimeoutSec < timeoutSec`.
- `tests/vm.nix` (backup block, around line 440): with `timeoutSec = 5` and a stub `wp` whose `db export` takes 8 s the backup completes; with `dumpTimeoutSec = 5` it fails with a timeout and leaves neither `db.sql` nor `db.sql.tmp`.

- [ ] First: add the VM subtest that exports a dump longer than a lowered `timeoutSec` and expect it to fail on the current code (this is the verification of the claim in 053); ask before running the VM tests.
- [ ] Edit `nix/modules/core/helper.nix` (option, `RuntimeMaxSec`, assertion), `nix/modules/core/settings.nix` (config JSON) and `src/muelle/config.py`, `src/muelle/helper.py`, `src/muelle/wordpress.py`. Copy how `settings.nix` hands `siteHelper` values to Python for other limits.
- [ ] Update the tests above, `docs/src/explanation/host-contract.md` (line 89) and the option reference text.
- [ ] Comment on 053: the helper timeout bullet and the `dump` budget are fixed; the other bullets remain.
- [ ] Run `scripts/check run` (the checks the changed files require, up to tier 1) and check the phase's behaviour. Fix issues if any. Ask before running `config-parity` and the NixOS VM tests.

### Phase 4: A group of its own for the site helpers

The site helper sockets belong to `muelle-site`, whose members are `muelle` and `muelle-backup`; `muelle-backup` no longer reaches the agent, the preview daemon or the `muelle` group's files.

**Contracts**

```nix
users.groups.muelle-site = { };
users.users.muelle.extraGroups = [ "muelle-site" ];
users.users.muelle-backup.extraGroups = [ "muelle-site" ];   # was [ "muelle" ]
systemd.sockets."muelle-site-<name>".socketConfig.SocketGroup = "muelle-site";
# reservedAccounts of services.muelle.wordpress gains "muelle-site"
```

**Tests**

- `tests/eval.nix`: the helper sockets have `SocketGroup = "muelle-site"`; `muelle-backup` is in `muelle-site` and not in `muelle`; an `appName` of `muelle-site` fails the assertion.
- `tests/vm.nix`: `muelle-backup` connects to a helper socket and to nothing of the agent's or preview daemon's sockets (`su -s /bin/sh muelle-backup`); the backup, the inventory timer and `muelle inventory` still work.
- `tests/vm-executor.nix`: the preview start still works (the store unit runs as `muelle-backup`).

- [ ] Edit `nix/modules/core/helper.nix`, `nix/modules/core/backups.nix`, `nix/modules/core/default.nix` and `nix/modules/wordpress/default.nix` (`reservedAccounts`).
- [ ] Update the tests above, `docs/src/explanation/host-contract.md` (group and migration note: members of `muelle` who reach helpers join `muelle-site`) and `docs/src/explanation/security.md` if it names the group.
- [ ] Comment on 053: the group bullet is done.
- [ ] Run `scripts/check run` (the checks the changed files require, up to tier 1) and check the phase's behaviour. Fix issues if any. Ask before running the NixOS VM tests.

### Phase 5: The backup preview daemon knows what runs

`extend` never shortens and stops at the maximum from the start; a record is running only while its services are; the sweep ends dead records and crashed starts; `up`, `down` and the sweep do not race; a site name that cannot be a host name is named as such.

**Contracts**

```python
# muelle.previewd
class Host(Protocol):
    def running_labels(self) -> set[str]: ...    # targets active or activating
class Previewd:
    def extend(self, label, seconds) -> dict[str, Any]   # max(expires, now+s), at most created+max_ttl
    def up(self, raw) -> dict[str, Any]          # lock around decision + record + prepare
    def sweep(self) -> dict[str, Any]            # also dead ready records, starting older than STARTING_MAX
STARTING_MAX = 900
# lock: <scratch>/records.lock (flock), taken by up, down and each teardown of sweep
# muelle.preview.label_for: "site name 'x' cannot be part of a preview host name"
```

**Tests**

- `tests/unit/test_previewd.py` with `FakeHost.running_labels`: `extend` by less keeps the expiry, by more moves it, past `created + max_ttl` stops there; a ready record without a running target is omitted by `list`, refused by `extend`, restarted by `up` (answer not `existing`) and removed by `sweep`; a `starting` record of 20 minutes is removed by `sweep`, one of 1 minute is not; `up` and `sweep` run in two threads with the fake `prepare` waiting between the record and the directories: nothing of the start is removed and it ends `ready`; two `up` calls for the last free place leave one.
- `tests/unit/test_preview.py`: `label_for` names a site `blog--old` as not usable in a host name, and an archive of another site as before.
- `tests/vm-executor.nix`: after `systemctl stop muelle-preview@<label>.target` the list omits it and a start works again; a hand-written `starting` record dated an hour ago and its directory are gone after the sweep; an `extend` beyond the cap reports the capped expiry.

- [ ] Edit `src/muelle/previewd.py` (`Host.running_labels` and `SystemHost`, the lock, `extend`, `up`, `list`, `sweep`) and `src/muelle/preview.py` (`label_for`). Copy `SystemHost.active_labels` for the systemd query, with `--state=active,activating`.
- [ ] Update the tests above, the `maxTtlSeconds` description in `nix/modules/core/previews.nix` ("from its start, whatever the extensions") and `docs/src/explanation/decisions/0003-executors-and-previews.md` (the sweep paragraph).
- [ ] Run `scripts/check run` (the checks the changed files require, up to tier 1) and check the phase's behaviour. Fix issues if any. Ask before running the NixOS VM tests.

### Phase 6: The agent keeps its jobs and its answers

An agent restart records a start that already went through as succeeded, old job records are removed, and stop, extend and list are answered while starts are in progress.

**Contracts**

```python
# muelle.agent
class Agent:
    def __init__(self, jobs, actions, *, max_skew=300, workers=4, fast_workers=2, slow=frozenset(), reconcile=None, clock=time.time)
    # reconcile: Mapping[str, Callable[[dict], dict | None]], keyed by action, given the unfinished record:
    # a result means succeeded, None means failed "agent restarted"
# muelle.preview_actions.make(cfg) -> (actions, slow={"preview.start"}, reconcile={"preview.start": ...})
```

```nix
# services.muelle.agent: systemd.tmpfiles "e <jobsDir> - - - <max 7d (2*maxSkew)>"
# muelle-preview-helper.socket: MaxConnections = agent.workers + 2
```

**Tests**

- `tests/unit/test_agent.py`: with `workers=1`, a start that blocks does not stop a `preview.list` from completing; `recover` records `succeeded` with the result when `reconcile` answers, `failed: agent restarted` when it answers none or raises, and leaves other actions failed as before.
- `tests/unit/test_previewd.py` or `test_agentd.py`: the reconcile of `preview.start` asks `list` and answers the view of a `ready` preview of that label only.
- `tests/eval.nix`: the tmpfiles rule and the helper's `MaxConnections`; age grows with `maxSkew`.
- `tests/vm-executor.nix`: after `systemd-tmpfiles --clean` with a record aged by `touch -d`, the old record and log are gone and a recent one stays.

- [ ] Edit `src/muelle/agent.py`, `src/muelle/agentd.py`, `src/muelle/preview_actions.py` and `nix/modules/core/executors.nix`, `nix/modules/core/previews.nix`. Copy the existing pool use in `Agent.submit`.
- [ ] Update the tests above and the `agent.workers` option description (lanes, `MaxConnections`).
- [ ] Run `scripts/check run` (the checks the changed files require, up to tier 1) and check the phase's behaviour. Fix issues if any. Ask before running the NixOS VM tests.

### Phase 7: Options and transport of backup previews

A configuration with a default lifetime outside the range, or with an address executor used by previews and no certificates, is refused at evaluation; the visitor never sees `X-Muelle-Origin`.

**Contracts**

```nix
# assertions (previews.enable or agent.previews.enable)
60 <= pcfg.defaultTtlSeconds && pcfg.defaultTtlSeconds <= pcfg.maxTtlSeconds
# main host, remote executor used by previews
executor.certFile != null && executor.keyFile != null && executor.serverCertFile != null
# banner (nginx): proxy_hide_header X-Muelle-Origin;
```

**Tests**

- `tests/eval.nix`: `defaultTtlSeconds` of 30, and of 2 days over a 1 day maximum, fail with their messages on both roles; an address executor with `insecureTransport` and no certificates used by previews fails with the new message (no interpolation error); with certificates it evaluates.
- `tests/vm-executor.nix`: a page through the main host has no `X-Muelle-Origin` header and its links are still rewritten.

- [ ] Edit `nix/modules/core/previews.nix` (assertions, the `banner` block, the guarded `proxy_ssl_*` lines, descriptions of `defaultTtlSeconds`, `maxTtlSeconds`, `maxPreviews`, `memoryMax`, `phpMemoryLimit` and `phpOptions`: "applies on the host that runs previews") and `nix/modules/core/executors.nix` (`insecureTransport` descriptions: the data plane is always mutual TLS).
- [ ] Update the tests above and `docs/src/explanation/host-contract.md` (executor hosts).
- [ ] Comment on 053: the `defaultTtlSeconds` assertion is done.
- [ ] Run `scripts/check run` (the checks the changed files require, up to tier 1) and check the phase's behaviour. Fix issues if any. Ask before running the NixOS VM tests.

### Phase 8: Confined mount services and writable site files

The services that mount the archive and the overlay have a memory limit and only what mounting needs, and the PHP of a backup preview can write its own copy of the site's files.

Open decision before the last two tasks: this phase assumes the spec promise stays and `ReadWritePaths` is fixed. If the maintainer prefers to drop the promise, the second task and the `Uploading a file` scenario are replaced by a spec line saying that the site's files are read-only in a backup preview.

**Contracts**

```nix
# muelle-preview-store@:   MemoryMax = pcfg.memoryMax; PrivateNetwork = all destinations local;
#   RestrictAddressFamilies, LockPersonality, RestrictRealtime, RestrictSUIDSGID, SystemCallArchitectures
# muelle-preview-overlay@: the same, PrivateNetwork = true
# muelle-preview-php@:     ReadWritePaths += "${scratch}/%i/merged"   (php only, not web, db or import)
```

**Tests**

- `tests/eval.nix`: the properties above, and `PrivateNetwork` of the store unit follows whether every destination `repo` starts with `/`.
- `tests/vm-executor.nix`: first, as a subtest that runs before the fix and is expected to fail, `nsenter -m` into the PHP unit and create `wp-content/uploads/x` in `merged` (EROFS today); then it passes, the file is in `upper` only, and starting the same archive again does not have it; the store and overlay units show `MemoryMax` and `PrivateNetwork`; start, serve and stop still pass.

- [ ] First: add the subtest that writes from the PHP unit's namespace and expect `EROFS` (this verifies the claim of 052); ask before running the VM tests.
- [ ] Edit `nix/modules/core/previews.nix`: confinement of the store and overlay units, `ReadWritePaths` of the PHP unit.
- [ ] Update the tests above, and `src/muelle/preview.py` docstring and `docs/src/explanation/decisions/0003-executors-and-previews.md` where they describe what the overlay allows.
- [ ] Run `scripts/check run` (the checks the changed files require, up to tier 1) and check the phase's behaviour. Fix issues if any. Ask before running the NixOS VM tests.

### Phase 9: One user per backup preview

Each running backup preview runs its database, import, PHP and web services as its own `muelle-preview-<n>`, so previews of different sites on one executor cannot read each other.

**Contracts**

```nix
users.users."muelle-preview-<n>"  # n = 1 .. maxPreviews, group of the same name; replaces muelle-preview
# units: no User=; CapabilityBoundingSet = [ "CAP_SETUID" "CAP_SETGID" ]; the step drops to the user in params.json
```

```python
# muelle.preview
@dataclass class Record: ... user: str            # "muelle-preview-<n>"
# muelle.previewd: Previewd._free_user() -> str; Host.prepare(layout, user, group) uses it
# params.json gains "user"; muelle-preview-step drops privileges before exec
```

**Tests**

- `tests/unit/test_previewd.py`: two starts get different users, a stopped preview's user is reused, a start with none free is refused like the maximum.
- `tests/unit/test_preview_steps.py` (new, fake `os`): the step sets groups, gid and uid in that order before it executes, and refuses to run without a `user`.
- `tests/eval.nix`: `maxPreviews` users exist; the units have no `User` and an empty set of capabilities after the drop.
- `tests/vm-executor.nix`: two previews started on one executor run as different users, and from the PHP of one, reading the other's `db.sock` and `merged` fails.

- [ ] Edit `src/muelle/previewd.py`, `src/muelle/preview.py`, `src/muelle/preview_steps.py` and `nix/modules/core/previews.nix`. Copy the user handling of `SystemHost.prepare`.
- [ ] Update the tests above, `nix/modules/wordpress/default.nix` (`reservedAccounts` for the `muelle-preview-<n>` names, by pattern or list) and `docs/src/explanation/host-contract.md` (users that stay free).
- [ ] Add a comment on 033 (`scripts/backlog comment 033`): the backup preview vhosts send no security headers and strip the upstream CSP; this was the last bullet of 052, which this change closes.
- [ ] Run `scripts/check run` (the checks the changed files require, up to tier 1) and check the phase's behaviour. Fix issues if any. Ask before running the NixOS VM tests.

## Next step

Run `/openspec-apply-change backups-and-previews-fixes` to implement the first phase.
