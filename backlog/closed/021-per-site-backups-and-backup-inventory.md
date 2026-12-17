+++
title = "Per-site backups and backup inventory"
type = "idea"
origin = "manual"
created = 2026-12-10
labels = [
    "roadmap",
]
github = 57
closed = "implemented"
closed_at = 2026-12-11
+++

## Context and goal

muelle manages **per-site backups** and exposes a **backup inventory** (last backup, age, size, count) for the CLI, the UI and the later restore/preview/update phases.

Blocked by [[016]].

## Initial proposal (to review)

- Behind a narrow `BackupStore`-shaped module boundary (create, list, info, prune now; `mount` and `extract` arrive with [[023]]/#60, their first users), with borg as the only adapter (ADR 0001: borg stays coupled).
- WordPress backup = consistent `wp db export` (or `mysqldump --single-transaction`) + site files, taken together in one job, one archive per site (`<kind>-<site>-<timestamp>`), excluding regenerable data (image conversion caches, page cache).
- Inventory from `borg list --json` / `borg info --json`, cached like the site inventory; age thresholds feed alerts later.
- Security recommendation for operators (host-contract): a dedicated key with `borg serve --append-only --restrict-to-path`, prune run on the repository side, so a compromised web host cannot delete its own backups.

## Open decisions

- Replace or coexist with an operator's existing whole-host backups?
- One repository per site or one shared repository with per-site archive prefixes?
- Who runs prune when the repository is append-only from the web host?
- Schedule and retention options per site.
- Keep the stack-components goal in mind: the DB dump step should be separable from WordPress logic.

## When starting this issue

- [ ] Refresh this issue's context with what the blocking issues actually resolved and implemented.
- [ ] Review ADR 0001 (decoupling): does this phase couple something new, or is it time to decouple something?
- [ ] Review `docs/src/explanation/host-contract.md` and update it with any new host assumption.
- [ ] Resolve the open decisions above (or record why they are deferred) before implementing.


## Release impact

Probably breaks host options or files. Per the versioning policy in [[032]]: ship the new behaviour in a v4.x minor alongside the old one, deprecate the old one with a warning, and remove it in v5.


## Decisions

Agreed with the maintainer when starting this issue. They answer the open decisions above; details and rationale are in the comments.

**Scope**
- muelle becomes the only owner of the backups of the sites it manages. Operators' coarse whole-host backups keep running in parallel until the new ones are validated; retiring them is [[035]] (blocked by this issue). muelle never edits an operator's backup jobs.
- **Static sites are out of scope** (CI/CD is their source of truth): no backups, no backup previews, no backup-based rollback. If they later get an accompanying filesystem, that data would need backups and this module should be able to cover it.
- WordPress first: one **atomic archive per site** with files and database, `<kind>_<site>_<timestamp>` (the separator `_` cannot appear in a site name, so one site's glob never matches another's; the inventory also checks names with an exact regex).

**Repositories and destinations**
- One shared repository **per destination**, per-site archive prefixes (`--glob-archives`). Every site goes to every destination; destinations and retention are global, not per site.
- Prune per destination: `host` (as today) or `external` (append-only key, prune from a trusted machine), documented in the host contract. Beware borg 1.x: a later full-access prune/compact makes an attacker's earlier deletions permanent; check the transaction log first.

**Execution**
- One orchestrator (`muelle-backup.service` + timer) walks the sites in series; a failing site (or destination) is recorded and the run continues. A per-destination `flock` in `<stateDir>/backups/locks`, taken *before* maintenance mode, is shared by manual runs: `systemctl start muelle-backup@<site>` (not a `muelle backup` command: the `muelle` user never holds the repository secrets).
- The site helper does only what needs the site's user: maintenance mode on/off and the database dump into a spool. `borg create` runs in one unit with a single backup identity (`CAP_DAC_READ_SEARCH`, one borg cache, secrets through `LoadCredential`, `ProtectSystem=strict`). Rejected: borg in each site's helper (a cache per site user against a shared repo, secrets everywhere). The helper of a backed-up site may write to the site's `root` (maintenance mode) and to its spool, `/var/lib/muelle-backup-spool/<site>` (outside `stateDir`, which tmpfiles will not populate with other owners); other helpers stay read-only.
- Maintenance mode: `off` | `dump` | `full`, default `dump`, per site.
- Behind a `BackupStore`-shaped module (create, list, info, mount, extract, prune), borg the only adapter (ADR 0001). The database dump is a separate module (`muelle.dump`, `mysql_dump(database, dest)`, MariaDB the only implementation) so stack components ([[030]]) can reuse it; maintenance mode, excludes and paths stay in `muelle.wordpress`.

**Options**
- `services.muelle.backups`: `schedule`, `destinations.<name>` (`repo`, `passphraseFile`, `sshKeyFile`, `prune`), `retention`, `staleAfterHours` (default 36, about 1.5 times the schedule interval).
- `services.muelle.wordpress.backup`: `maintenanceMode`, `defaultExcludes` (replaceable), `excludes`. Per site `backup`: `enable` (default true), `maintenanceMode`, `excludes`. Excludes are unioned with `defaultExcludes`; contents are excluded, directories kept (borg `fm:<dir>/*` patterns: `sh:<dir>/**` also drops the directory).
- Default excludes: see the round 3 comment. `uploads-webpc` is excluded until a real restore test says otherwise.

**Inventory**
- Cache in `<stateDir>/backups/<site>.json`, written by the backup unit (it alone holds the repository secrets): per site and destination `archives`, `last`, `age_seconds`, size of the last archive, `last_run` (state, error, duration) and `stale`; repository size once per destination. A daily `muelle-backups-inventory` unit completes it from `borg list/info --json` (and notices archives removed from outside).
- CLI `muelle backups [site]` reads the cache (exit 1 if a site has no backup or is stale); refresh with `systemctl start muelle-backups-inventory` (no `--refresh`, so `muelle` gains no rights over units). Separate from `muelle inventory`.

**Deprecation of `services.mysqlBackup` registration**
- v4.x: new option `services.muelle.wordpress.registerMysqlBackup` (a sibling of `wordpress.backup`) (default `true`, nothing changes on upgrade); warning when it is `true` and `services.mysqlBackup.enable` is `true`, pointing to [[035]]. Entry in `upgrading.md`, host contract updated.
- v5: removed with `lib.mkRemovedOptionModule`, no alias ([[032]] "Expected majors").

**Release impact:** additive in a v4.x minor (new options, new units, new helper actions, new CLI command); the deprecation warns, the removal waits for v5. Host release; the CI action is unchanged.

**Validation required before [[035]] can retire anything:** a real restore with the default excludes, including the `uploads-webpc` case.

## Comments

### 2026-12-10T17:43:34Z

#### Discussion so far (not final decisions yet)

**Scope: muelle owns the backups of the sites it manages.** The goal is that, eventually, a muelle site's backups are only the ones muelle defines and runs. Coarse whole-host backups an operator already has (e.g. a borg job over the whole web root plus `services.mysqlBackup` dumps) stay in place until the new system has been validated for a while; retiring them is tracked in the follow-up issue linked below. muelle never disables or edits an operator's own backup jobs: it only stops adding its databases to `services.mysqlBackup` (deprecated in v4.x, removed in v5).

**Static sites are out of scope.** For static sites the source of truth is muelle's CI/CD: no backups, no backup previews, no rollback from backups. If static sites later get an accompanying filesystem (mounts with files that do not come from CI), those filesystems will need backups, and this module should be able to cover them.

**WordPress backup: atomic per site, files + database together**, in one archive per site. Idea under discussion: put WordPress in maintenance mode (`wp maintenance-mode activate`) around the database dump and deactivate it afterwards.

#### Open points raised in the discussion

- **Repository per site vs shared.** Leaning towards **one repository per destination, shared by all sites, with per-site archive prefixes** (`wordpress-<site>-<timestamp>`): borg's `--glob-archives` / `-a` scopes `list`, `info` and `prune` to one site's prefix, so per-site retention and inventory do not need per-site repositories, and operators configure one repo (and one key) per destination instead of one per site. Cross-site deduplication is a bonus.
- **Limitations noted:**
  - A borg repository allows one writer at a time: backups of different sites to the same repo are serialized (one job iterating sites, or waiting on the lock).
  - With a shared repo and one key, the backup job can read every site's archives (it already runs with access to every site, so no new exposure).
  - Maintenance mode means a short outage. If it only covers the dump, files (uploads) can still change while `borg create` reads them; if it covers dump + files, the outage lasts as long as the file backup. `--single-transaction` already gives a consistent InnoDB dump without maintenance mode; maintenance mode only buys DB/files consistency. MyISAM tables are not covered by `--single-transaction`.
  - The site helper is read-only today. Maintenance mode writes `.maintenance` into `root`, and the dump needs a writable spool: the backup action(s) need their own `ReadWritePaths`.
  - Who runs borg: muelle's user cannot read site files (each site has its own user). Either a root (or per-site) unit runs `borg create`, or the helper streams the dump/files. To decide.
  - Secrets (repo passphrase, SSH key) arrive through options, read with `LoadCredential`.
  - Append-only + repository-side prune: with a shared repo, prune runs on the repository side for all sites at once, so per-site retention must be expressible there (or prune stays host-side and append-only is optional).

### 2026-12-10T17:50:14Z

#### Decisions, round 2 (agreed)

- **One shared repository per destination**, per-site archive prefixes. Agreed.
- **Resilient, serialized runs**. One `muelle-backup.service` + timer walks the sites one by one; a failing site is recorded (per-site status, backup inventory) and the run continues with the next. Manual `muelle backup <site>` and the orchestrator take a per-repository `flock` in `<stateDir>/locks` *before* entering maintenance mode, so no site waits for borg's lock while in maintenance.
- **Maintenance mode is configurable per site**: `off` | `dump` | `full` (dump + files). Default: `dump`.
- **Who runs what** the site helper does only what needs the site's user: maintenance mode on/off and the database dump into a spool (MariaDB authenticates by unix_socket). `borg create` runs in one unit as a single backup identity with `CAP_DAC_READ_SEARCH` (read everything, write nothing), one borg cache, secrets via `LoadCredential`, `ProtectSystem=strict`. Rejected: borg inside each site's helper, because every site user would have its own borg cache (resynced against the shared repo on every run) and would need the repo secrets.
- **Prune**: supported both ways per destination: host-side prune (as today) or append-only + repository-side/external prune, documented in the host contract. Hosted borg providers typically offer append-only keys but do not prune for you: prune then runs from a trusted machine with a full-access key. Caveat (borg 1.x append-only): a later full-access prune/compact makes an attacker's earlier deletions permanent; check the transaction log first.

### 2026-12-10T20:02:11Z

#### Decisions, round 3 (agreed): options and excludes

**Options.** Global, kind-agnostic, in `services.muelle.backups`: `schedule`, `destinations.<name>` (`repo`, `passphraseFile`, `sshKeyFile`, `prune = "host" | "external"`) and one `retention`. Every site goes to every destination; destinations and retention are not per-site. Core reads no kind options (registry only), so kind-wide backup options live in the kind's namespace:

- `services.muelle.wordpress.backup`: `maintenanceMode` (`off` | `dump` | `full`, default `dump`), `defaultExcludes`, `excludes`.
- `services.muelle.wordpress.sites.<s>.backup`: `enable` (default true), `maintenanceMode` (defaults to the kind's), `excludes`.
- `excludes` of the kind and of the site are **unioned** with `defaultExcludes`. `defaultExcludes` is a separate option the operator can replace, so a default can be dropped without touching muelle.

**Default excludes** (relative to `root`; surveyed on a real multi-site host: regenerable caches and other backup plugins' archives, nothing else): `wp-content/cache`, `wp-content/et-cache`, `wp-content/uploads-webpc` (Converter for Media's webp copies: 35% of the largest site), `wp-content/smush-webp`, `wp-content/languages/mo-cache`, `wp-content/upgrade`, `wp-content/upgrade-temp-backup`, `wp-content/updraft`, `wp-content/ai1wm-backups`, `wp-content/backups-dup-pro`. The nginx page cache lives outside `root`, so it is not in the backup anyway.

**Exclude contents, keep directories** (`wp-content/cache/*`, not `wp-content/cache`), so the directory is archived empty with its owner and mode and plugins find it after a restore or preview. To verify against the borg version in use when implementing.

**Risk to validate: `uploads-webpc`.** Without it, the site may serve the original image or return 404 for URLs pointing at the webp, depending on the nginx rules. Before fixing the defaults, do a real restore (manual, or the first preview of [[023]]) with it excluded; if images break, drop it from `defaultExcludes` and keep the rest. After a restore the webp copies have to be regenerated (the plugin has a bulk conversion): a task for [[024]].

Observations from the survey, for docs: wp-cli run with an unexpanded `$XDG_CACHE_HOME` creates a literal directory of that name under `root` (host-side quirk: exclude it per site or fix the caller); an unused `updraft` directory of old archives can weigh hundreds of MB.

### 2026-12-10T20:53:00Z

#### Departures from the proposal, found while writing the implementation plan

1. **Manual run of one site is `systemctl start muelle-backup@<site>`**, not `muelle backup <site>`: the repository secrets belong to the backup identity, so the `muelle` user cannot run borg. Same per-repository lock as the scheduled run.
2. **`BackupStore` implements create, list, info, prune first.** `mount` and `extract` arrive with restore ([[024]]) and previews ([[023]]), their first users.
3. **Archives are named `<kind>_<site>_<timestamp>`** (underscore instead of hyphen): site names may contain hyphens but never `_`, so a prefix glob of one site cannot match another site's archives (`wordpress_foo_*` vs `wordpress_foo-1_*`). borg filters by glob only; the inventory also validates names with an exact regex. Supersedes the `wordpress-<site>-<timestamp>` format in the Decisions section.
4. **A site already in maintenance mode is not touched** (muelle neither activates nor deactivates it) **but is still backed up**; the run records `maintenance_was_active`.
5. **The helper of a site with backups may write to its `root`** (wp-cli writes `.maintenance` there) and to its spool; other helpers stay read-only.

### 2026-12-10T23:54:27Z

#### Review of the borg layout (after the first implementation landed)

**Verdict: one shared repository per destination is still the right call.**

- **Deduplication.** Most of the gain is across days of the same site (immutable uploads, a slowly changing SQL dump; borg's content-defined chunking copes with inserts). Cross-site dedup (WordPress core, same-version plugins and themes) is real but modest, and it only works because every site shares the repository key. Compression (`auto,zstd`) happens after dedup, so it does not interfere. The dump in the spool changes mtime/ctime on every run, so it is re-read each time; its chunks still dedup.
- **Costs of the shared repository** (accepted in rounds 1-2, listed for the record): one passphrase/key reaches every site's archives; one corrupted repository affects all sites; `borg check` time grows with the repository; deleting a site means pruning/deleting by glob and compacting.

**Prune: gaps found**, tracked in [[037]]:

1. `compact` runs once per site and destination instead of once per run.
2. `prune = "external"` has no documented command; running `borg prune` without `-a` on the shared repository applies the retention to the whole repository.
3. Archives of removed sites are never pruned and nothing reports them.
4. (No change) Host-side prune only runs after a successful `create`, so a site failing for weeks keeps archives past its retention until it succeeds again. Intended.

#### Pending tasks

- [ ] [[037]]: compact once per run, document external prune per site, handle orphaned archives.
- [ ] Periodic `borg check` (not scheduled anywhere today): decide frequency and where it runs, especially for `external` destinations. Not covered by [[037]].

### 2026-12-11T09:43:32Z

Closing: the feature landed in PR #77 (per-site backups and inventory) with follow-ups PR #78, PR #80, PR #81 and PR #84 (closes [[037]]: compact every N days, documented external prune, orphaned archives).

What was left open here moved:
- **Restore validation** (a real restore with `wp-content/uploads-webpc` excluded) goes to the first preview of [[023]], which is the natural first consumer; added to its checklist. [[035]] also needs a tested restore before retiring the coarse backups, and now points to [[023]]/#60.
- **Periodic `borg check`**: [[040]].
- **Stale/age and repository sizes read from the cache**: [[038]] (independent bug, does not block this).
