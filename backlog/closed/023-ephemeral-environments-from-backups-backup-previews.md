+++
title = "Ephemeral environments from backups (backup previews)"
type = "idea"
origin = "manual"
created = 2026-12-10
labels = [
    "roadmap",
]
github = 59
prs = [
    91,
]
closed = "implemented"
closed_at = 2026-12-11
+++

## Context and goal

**Ephemeral environments from a backup**: start a temporary, isolated copy of a site at an older backup to inspect it ("backup preview"), with a TTL (e.g. 1 h) and complete cleanup. The same primitive is reused as the staging environment for automatic updates.

Blocked by [[021]] and [[022]].

## Initial proposal (to review)

- **Files:** `borg mount` (FUSE, read-only, lazy) as the lower layer of an **overlayfs** with a scratch/tmpfs upper layer. Near-instant start, real uploads included, no ZFS or copy needed. Fits `BackupStore` (restic also mounts).
- **Database:** an ephemeral MariaDB per preview (`--skip-networking`, datadir on scratch), importing the dump from the archive.
- **PHP:** an ephemeral php-fpm per preview (not a shared pool): a transient unit with `DynamicUser`, **`PrivateNetwork=true`** (no outbound traffic at all: mail, payment APIs, webhooks, plugin phone-home, CDN purges), unix sockets to nginx, and **`RuntimeMaxSec`** as the TTL enforced by systemd.
- **Cleanup:** `ExecStopPost` unmounts the overlay and borg, deletes scratch and removes the route. A periodic sweep removes orphans.
- **Read-only-ish wp-admin:** the real guarantee is ephemeral + isolated; on top, a mu-plugin for read-only UX: `DISALLOW_FILE_MODS`, `DISALLOW_FILE_EDIT`, `AUTOMATIC_UPDATER_DISABLED`, `DISABLE_WP_CRON`, `WP_CACHE=false`, and a `user_has_cap`/`map_meta_cap` filter removing `edit_*`, `upload_files`, `install_*`, `update_*`, `delete_*`, `manage_options`. A SELECT-only DB user breaks login (session tokens, transients), so no.
- **URLs:** `WP_HOME`/`WP_SITEURL` in the injected config are not enough: content has absolute prod URLs (uploads in posts, builder CSS). Use `sub_filter` on the proxy for HTML/CSS/JS with `Accept-Encoding ""` upstream.
- **Banner:** injected with `sub_filter '</body>'` on the proxy (kind-agnostic: also usable for static previews): "backup preview", date, archive, size, remaining TTL; links back to the site page in muelle and to "restore this backup in prod" (only opens the confirmation screen). Hide the site's CSP in previews so the banner is not blocked.
- Previews served at `<slot>-<site>.<muelle domain>`, proxied from the main host to the executor.

## Open decisions (validate in a spike)

- overlayfs with a FUSE lower layer.
- borg repository lock while mounted vs scheduled `borg create` (short TTL, `--lock-wait`).
- Read performance of large media libraries over the mount.
- Checklist of WordPress breakages: multisite (`DOMAIN_CURRENT_SITE`), `advanced-cache.php`/`object-cache.php`, security plugins rejecting unknown hosts, redirect plugins, CDN rewrites, fixed cookie domains, HSTS.
- wp-admin login in previews: prod credentials from the backup, or auto-login from the forward-auth user?
- TTL default, extension button.

## When starting this issue

- [ ] Refresh this issue's context with what the blocking issues actually resolved and implemented.
- [ ] Review ADR 0001 (decoupling): does this phase couple something new, or is it time to decouple something?
- [ ] Review `docs/src/explanation/host-contract.md` and update it with any new host assumption.
- [ ] Resolve the open decisions above (or record why they are deferred) before implementing.
- [ ] Use the first preview as the first real restore test of the [[021]] backups: check that the archive extracts, the dump imports and the site renders, and that excluding `wp-content/uploads-webpc` (in `defaultExcludes`) does not break images. If it does, drop it from `defaultExcludes` and keep the rest (inherited from [[021]]).
- [ ] Record the result here: [[035]] needs a tested restore before the coarse backups are retired.

## Comments

### 2026-12-10T17:43:55Z

**Context (decided while starting [[021]]): static sites and backups.** For static sites the source of truth is muelle's CI/CD. They get no muelle backups, and therefore no backup previews, no restore from backups and no backup-based rollback; their rollback/promote stays release-based ([[003]]). If static sites later get an accompanying filesystem (mounts with files that do not come from CI), those filesystems will need backups, and the backup-based features would then apply to that data.

### 2026-12-10T20:52:58Z

**Departures from the first proposal (decided while planning the implementation of [[021]]):**

- `BackupStore` implements `create`, `list`, `info` and `prune` first. `mount` and `extract` arrive with this issue's consumer (restore / previews), where they get their first user; this issue should add them to the port.

### 2026-12-11T12:15:23Z

**Spike result ([[023]], part 1: backup preview from a borg archive).** Throwaway, run by hand on a host with real backups (borg 1.4.5, NixOS, systemd 262, remote repository over ssh, WordPress sites from 100 MB to 26 GB). Nothing of it is in the branch; all of it was cleaned up afterwards.

#### What worked

Chain tested end to end: `borg mount` → overlayfs → ephemeral MariaDB → ephemeral php-fpm → nginx, each as a transient unit. The home page, `wp-login.php` and an uploaded image were served (200) from the mounted archive of a small site.

- **overlayfs over a FUSE lower layer works.** `lowerdir=<borg mount>/<site root>`, upper and work on a plain directory. A `sed` on `wp-config.php` copied it up into the upper layer and left the archive untouched; that is how `DB_HOST`, `WP_HOME`/`WP_SITEURL` and the `DISALLOW_FILE_*` constants can be injected without a writable site.
- **No setuid `fusermount` is needed.** `borg mount -f -o allow_other` runs as the unprivileged backup identity with only `AmbientCapabilities=CAP_SYS_ADMIN CAP_DAC_READ_SEARCH` (the second one so it can read dumps written `0600` by the site user). It mounts with `ro,default_permissions,allow_other`. NixOS provides no `fusermount` wrapper by default and `/etc/fuse.conf` does not exist, so `user_allow_other` is not required in this mode.
- **Secrets stay with the backup identity.** The credentials were loaded with `LoadCredential=` into that unit only. The php-fpm and nginx units (separate `DynamicUser`s) only see the mount point.
- **Ephemeral MariaDB:** `mariadbd --skip-networking --skip-grant-tables`, socket in a `RuntimeDirectory`, datadir in a `StateDirectory`, `PrivateNetwork=yes`. Importing a 230 KB dump took 1 s. `wp-config.php` points `DB_HOST` at `localhost:<socket>`.
- **`PrivateNetwork=yes` on php-fpm works** with unix sockets to MariaDB and nginx (the socket files are on the shared filesystem); `file_get_contents('http://…')` fails inside it and succeeds in a control unit.
- **Cleanup:** `ExecStopPost=umount -l <mountpoint>` in the mount unit leaves no mount behind. Without it, stopping `borg mount -f` leaves a stale FUSE mount ("Transport endpoint is not connected") until someone unmounts it, so the sweep of orphans must also unmount.
- **Read performance** (small site, 325 MB of uploads, remote repository): 46 s cold for a full sequential read (~7 MB/s, dominated by the remote and decompression), 2 s warm. Lazy reads make start-up independent of site size; a page view touches little. Whole-library operations (thumbnail regeneration, search) over the mount would be slow.

#### What does not work as proposed

1. **`borg mount` holds a shared repository lock for as long as it is mounted**, which blocks every exclusive operation (`create`, `prune`, `compact`): `borg with-lock --lock-wait 3` timed out with the mount active and succeeded right after it stopped. A preview would make the scheduled backup of *every* site in the shared repository fail. **`borg --bypass-lock mount` avoids it**: with it, the exclusive lock was acquired while the archive stayed mounted and readable. The cost: a concurrent prune+compact that deletes the mounted archive would turn reads into I/O errors; the TTL bounds it, and the preview can refuse an archive that is being deleted. I recommend `--bypass-lock` for previews (documented in the host contract as a borg-version assumption).
2. **`DynamicUser=yes` implies a private `/tmp` and `/var/tmp`**: a scratch directory under `/var/tmp` was invisible to the transient units. The scratch/state directory must live elsewhere (e.g. under `<stateDir>`) and be bound into the units with `BindReadOnlyPaths=`/`ReadWritePaths=`.
3. **Transient units have an empty `PATH`** (`mariadb-install-db` needs `sed`, coreutils); the units must set it.
4. **The dump is `0600` and owned by the site user**, so only a process with `CAP_DAC_READ_SEARCH` (or root) can import it; ownership of everything in the archive is that of the original site user, which is not the `DynamicUser` of the preview (files were world-readable here; `wp-config.php` with mode `0640` would not be). `borg mount -o uid=,gid=` to remap ownership needs testing.

#### Inherited validation from [[021]]: `wp-content/uploads-webpc`

On a site with a Converter-for-Media setup (17 GB of uploads, 9 GB of `uploads-webpc`), the latest archive contains the directory entry but nothing under it, and 32,129 original jpg/png in `uploads`. The vhost muelle generates serves images with `try_files /wp-content/uploads-webpc/... $uri =404`, i.e. it falls back to the original. **Excluding `uploads-webpc` does not break images** with that vhost, so it stays in `defaultExcludes`. (Caveat: a vhost without that fallback, or the plugin's PHP-loader mode, would; previews must use muelle's vhost rules.) The first end-to-end restore was of a small site; a large site's preview is still to be exercised once the implementation exists.

#### Requirements this puts on the executor ([[022]])

- The mount unit needs the backup identity's credentials and `CAP_SYS_ADMIN`; whichever host runs a preview needs the repository secrets for the destination. **An executor that previews backups holds backup secrets**, which weighs on the transport and on what a compromised main host may ask of it (a job names an archive, never a command).
- It needs FUSE (`/dev/fuse`), overlayfs, cgroup v2 and systemd (transient units, `RuntimeMaxSec`, `PrivateNetwork`, `DynamicUser`).
- Jobs must be long-running with a state record (mount → DB import → serve → expire) and idempotent cleanup.

#### Not tested

Multisite, `advanced-cache.php`/`object-cache.php`, security plugins rejecting unknown hosts, redirect plugins, CDN rewrites, fixed cookie domains and HSTS: tested sites had none of them; the list in the issue stays as a documented checklist. wp-admin login with the restored users (production credentials in the backup) was not tried, and the login-vs-auto-login decision is open for the maintainer. A large site (26 GB) was only inspected through `borg list`, not mounted.

### 2026-12-11T13:51:09Z

Implemented in PR #91 (experimental). Departures from this issue's proposal:

- One executor runs all previews (`previews.executor`); previews share one static `muelle-preview` user (the boundary is previews vs host, not between previews).
- The archive is mounted with `borg --bypass-lock` so backups keep running; pruning a mounted archive makes the preview return I/O errors (the TTL bounds it).
- Local executor: the main host's nginx proxies to per-preview unix sockets. Remote executor: nginx proxies to `executors.<name>.dataAddress` with pinned `proxy_ssl_*`; only the local path is exercised end to end in the VM test.
- A root helper (socket-activated, `muelle` group only) validates parameters and writes files read by static template units; nothing from a request reaches a command line.
- No restore link in the banner; wp-admin login uses the backup's own credentials (no auto-login).
- Found by the VM test: a backup taken in maintenance mode carries `.maintenance`; the preview hides it with an overlay whiteout.
- Multisite, `advanced-cache`/`object-cache` drop-ins, CDNs and HSTS are untested.

Details: `docs/src/explanation/decisions/0003-executors-and-previews.md` and `docs/src/guides/backup-previews.md`.

### 2026-12-11T16:06:45Z

Decision from validating previews on real hosts: a preview no longer restricts the site's own permissions.

The proposal had a must-use plugin for a read-only UX (it removed the capabilities to edit, upload, install and manage options). On a real WordPress site that hid the menus, pages, theme panels and design options an admin wants to inspect in a restored copy, and it was never a security boundary: any plugin can bypass a capability filter.

What the preview guarantees is unchanged and does not depend on it: the archive is mounted read-only, writes land in a scratch layer and a database that are deleted with the preview, there is no network and no mail. The must-use plugin now only stops mail and automatic updates; `DISALLOW_FILE_MODS`, `DISALLOW_FILE_EDIT`, `AUTOMATIC_UPDATER_DISABLED` and `DISABLE_WP_CRON` stay.

Consequence for the restore work: a restore always starts from the archive, never from a preview, whose state diverges as soon as someone saves something.

Per-table database grants (read-only content tables, writable options and user meta) were considered as a best-effort write block and left out: `wp_options` has to stay writable and holds the design settings, so it could not be a guarantee. Guide updated in the same PR.

### 2026-12-11T16:17:47Z

Result of the first previews on real hosts, for the checklist item "use the first preview as the first real restore test of the [[021]] backups" (needed by [[035]]).

Setup: the main host starts previews on a separate executor over mTLS; the executor holds the borg repository. Sites tested: a small WordPress site, and a large one (about 17 GiB of files).

**The backups restore.** For both sites the archive mounted, the dump imported, and the site rendered with its theme, its admin and its uploads. Images of the large site loaded, including with `wp-content/uploads-webpc` excluded from the archive, so that exclusion does not break a restored site.

**Measured on the large site**
- `muelle preview start` returned in 1 min 8 s.
- About 430 MiB of memory in total (MariaDB, PHP and the archive mount) and 7.4 MiB of disk: the 17 GiB are not copied, the archive is read through the read-only mount.
- A backup run while a preview was mounted was not blocked (`borg --bypass-lock`), and `extend` and the expiry by the sweep timer worked.

**Findings from the real hosts, fixed in the PR**
- `stop` removed the directories while units were still stopping and left two units `failed`; it now stops them all in one call, resets their failed state, and the VM tests check that none is left failed after `stop`, after the sweep and after a failed start.
- An executor host does not need to be a full muelle host (`services.muelle.enable`); it needs its own decryptable backup credentials, and TLS keys that nginx can read (documented in the host contract).
- Errors now name the unit that failed first instead of "A dependency job failed", and a refused TLS peer is one log line instead of a traceback.
- A preview keeps the site's own permissions instead of hiding admin menus (decision above); the URL is now `<site>-<six hex digits of the archive>`.

**Not covered:** multisite, `advanced-cache.php`/`object-cache.php`, CDN rewrites and HSTS (the issue's checklist of breakages); the tested sites had none of them.
