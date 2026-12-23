+++
title = "Cleanups: shared helpers, dead code and module placement in Python and Nix"
type = "task"
origin = "explore"
created = 2026-12-17
labels = []
prs = []
+++

Found while checking the code for duplication. Internal only, no change of behaviour intended unless noted. Part of [[043]]; the operator-visible renames are in [[059]].

**Duplicated logic**
- **UTC time formatting and parsing**, eight copies of `"%Y-%m-%dT%H:%M:%SZ"` (`state.py:16-17`, `cache.py:33-50`, `inventory.py:29`, `prune.py:20,35`, `index.py:84-86`, `cli.py:60`, `preview.py:207,230,376`, `previewd.py:223`) and the archive stamp format (`backup.py`, `backup_inventory.py:44`); three copies of "now in UTC" (`backup._now`, `preview.now`, `cache.utcnow`). One `timeutil.py`.
- **Atomic writes and "create once"**: `state.write_atomic` / `write_json_atomic` versus `wordpress.py:155-163`, `preview_steps.py:38-41`, and two O_EXCL creators (`jobs.py:68-72`, `receive.py:115`). One `fsutil.py`.
- **Tolerant JSON read** in `state.py:60-72`, `backup.py:219-223`, `backup_inventory.py:172-176`, `cache.py:112`, `index.py:145`, `jobs.py:76-116`, `preview.py:212-217`: one `read_json(path, default)`.
- **flock context managers**: `state.py:84-88`, `backup.py:63-77`, `cache.py:163-170`.
- **Id and name grammars**: `receive.py:27-32`, `client.py:142`, `jobs.py:23` (a third id grammar), `cli.py:109` (a fourth), `protocol.py:41`, `static/vhosts.nix:94`, `preview.py:40` against `previews.nix:164` (label pattern). Put them in `protocol.py` and add a config-parity test for the Nix side.
- **Action and environment tuples** at `client.py:140`, `receive.py:182,282`, `worker.py:177-185`, `protocol.py:19`; `protocol.Action` is never imported. Define `ACTIONS` and `NOTICE_ACTIONS` once.
- **Pruning logic**: `worker.py:135-137` and `prune.py:46-49`; and three orderings for "last deploy" (`deployed_at` versus mtime of `meta.json`, see [[045]]).
- **Archive name grammar** `<kind>_<site>_<stamp>` in `backup.py`, `backup_inventory.py:44-52` and `preview.py:38`.
- **Constants**: `MAX_AGE = 26h` in `inventory.py:140` and `backup_inventory.py:406`; `SERVE_TIMEOUT` twice in `previewd.py:41-42`.
- **Line-JSON request/response**: `previewd.serve/request` (`previewd.py:276-321`) and `helper.serve/request` (`helper.py:400-454`) differ in max size (16 versus 64 KiB), exit codes for refusals and handling of invalid JSON; extract `socket_rpc.py`. Three dispatch tables of the same shape (`previewd.handle`, `agentd.ACTIONS`, `helper.ACTIONS`).
- **subprocess wrappers** (`wordpress.py:70-77`, `previewd.py:60-63`, `store.py:49-63`, `preview_steps.py:73-106`, `certs.py:34`).
- **Job record sequence** `write_job + write_status + log` at `cli.py:137-160` and `worker.py:200-226`; two builders of nearly the same payload dict (`protocol.py`).
- Twenty `class XError(Exception)` with `ActionError` in `sites.py:23` used by agent, previewd and preview: move to `errors.py` with a common base.

**Dead or write-only code** (`quoted()`, `STATES`, `JobState`, `protocol.Action`, `inventory.path()` and the duplicate `SERVE_TIMEOUT` moved to [[068]])
`executor.LocalExecutor` (tests only), `WordPressSite.app_name` (`wordpress.py:46`), `cache.Spec.refreshed_by`, `bi._remove_legacy_files` (v4.3), the unused `InventoryError` handling, `read_repositories` handling `config.backups is None`, `agent.PROTOCOL` versus `protocol.PROTOCOL` (same name, unrelated), the `Params.label` recomputation (`preview.py:82-84`), the duplicate `no backup` check (`backup.py:124` and `187`), `if not passphrase` / `if passphrase` (`backup.py:168-171`), `index.py:45 updated`, and the duplicate capability check (`inventory.py:186`, `213`). `config.KINDS` (`config.py:264`) and `helper.ACTIONS` (`helper.py:31`) are two per-kind tables that must stay in sync.

**Structure**
- Move the slot and release helpers (`slots`, `preview_slots`, `current_release`, `subdirs`, `mtime`, `log`) out of `worker.py`, and `read_meta`/`deployed_at` out of `index.py`, into a `layout.py`.
- `backup_inventory.py` imports from `backup.py` and the reverse is worked around by a lazy import (`backup.py:184`): move the naming and run-record helpers to a leaf module.
- `preview.py` mixes request validation, layout, records and the generated nginx, php-fpm, mariadb and wp-config text: split model and rendering.
- Long functions: `cli.run` (19 branches; a dispatch dict), `receive.validate` (16; per-field groups), `agent.handler_for`, `preview_steps.run`, `backup.run_site` (extract a maintenance context manager). Python parameters named `env` that mean the process environment (`client.py:94`, `store.py:44`): call them `environ`.
- File names that read as another concept: `archive.py`, `store.py`, `jobs.py`, `helper.py`, `preview*.py` (see [[059]]).
- Two classes named `Entry` (`index.py:21`, `cache.py:410`) and two named `Job` (`index.py:34`, `jobs.py`); `LocalExecutor` versus the `local` executor in Nix.
- `index.latest_jobs` ordering relies on one-second `created` plus an `ACTION_ORDER` hack (`index.py:77-92`): a monotonic sequence in the job record would remove it.
- `Rejected` is used for notices where `ignored` is a return value (`receive.py`), and `detach_worker` setup failures leave a job `queued` (see [[045]]).
- Docstrings that say "site table" for the registry (`receive.py:3`, `cli.py`).

## Nix

- **Four divergent systemd sandbox sets** (`nix/modules/core/units.nix:17-27`, `helper.nix:86-110`/`236-271`, `backups.nix:76-96`, `executors.nix:181-199`, `previews.nix:75-95` and `416`, `437`, `532`, `wordpress/hardening.nix:79-80`): always `NoNewPrivileges`, `PrivateTmp`, `PrivateDevices`, `ProtectSystem=strict`, `ProtectHome`, `ProtectKernelTunables`, `ProtectControlGroups`, `RestrictSUIDSGID`; some add `ProtectKernelModules`, `LockPersonality`, `CapabilityBoundingSet=""`, `RestrictAddressFamilies`. They drift (units.nix lacks `ProtectKernelModules`, executors lacks `LockPersonality`). A `lib/hardening.nix` with `base` and `strict`, composed with `//` (asked for in [[013]]).
- **vhost preamble**: `forceSSL` plus `useACMEHost`, error and access logs, `headers.render` in `static/vhosts.nix:47-60` and `wordpress/vhost.nix:29-37`; `noindex, nofollow` appears five times and `no-store` four times (`nginx/default.nix:87-93,105-108`, `static/vhosts.nix`, `core/previews.nix:164-170,332-339`). Put them in `headers.nix` and a `tlsVhost` helper; import `headers.nix` once (it is imported in `nginx/default.nix:12`, `vhosts.nix:17`, `vhost.nix:13`).
- **Private and public preview vhosts** repeat the same `root` and `extraConfig` (`static/vhosts.nix:63-85` and `98-115`).
- **Timers**: `muelle-prune`, `-index`, `-inventory`, `-backup`, `-backups-inventory`, `-preview-sweep` are hand-written in `core/units.nix:100-161`, `backups.nix:180-236`, `previews.nix`; a `mkOneshotTimer` would remove about 60 lines and give consistent names (the plural `muelle-backups-inventory` stands out).
- **Option descriptions repeated**: `acmeHost` four times with three descriptions (`static/default.nix:31`, `wordpress/options.nix:28`, `nginx/default.nix`, `core/default.nix`); `memoryMax`, `cpuQuota`, `timeoutSec` in `helper.nix`, `previews.nix`, `executors.nix`. Share option factories.
- **`core/previews.nix` is 593 lines** mixing options, banner JavaScript (`:100-110`), nginx `extraConfig` strings, eight unit templates and the executor-side and main-host-side config; split into `previews/options.nix`, `units.nix`, `nginx.nix`, `banner.nix`, as `wordpress/` already is.
- **Label patterns in Nix and Python**: `previews.nix:164` and `static/vhosts.nix:94` against `preview.py:40`; see the id grammars above.
- **Dead or transitional**: the removed-option modules (`core/default.nix:32-36`, `static/default.nix:75-79`, `175-181`) with the next major; `services.muelle.registryEntries` is internal.
- `registry.nix:99` mentions `publicApex` among CI options while the specs and glossary do not; `static/default.nix` and `wordpress/default.nix` differ on `domain` (nullOr versus required).

Related: [[059]].
