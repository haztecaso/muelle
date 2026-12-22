# Upgrade notes

Changes to the host configuration needed when updating the flake input.
Releases not listed need none.

## Next release: WordPress sites are isolated from each other

Host changes (WordPress sites are experimental, so this is a minor change).
The action and the payload are unchanged. On the first switch:

- `wp-config.php` of each site becomes `0600` (the site's user owns it), set
  by a new `muelle-wp-config-<appName>.service` per site. Any other reader (a
  script as another user) stops working. If the file belongs to someone
  else (root, a former user) the unit fails and `switch` reports it: `chown`
  it to the site's user once.
- Each site's php-fpm pool is limited to its `root`, `/tmp` and `/nix/store`
  (`open_basedir`), cannot see the other sites' roots, and listens on a
  socket only nginx can open. If a plugin needs another path, add it with
  `wordpress.sites.<name>.hardening.isolation.openBasedir`, or set
  `hardening.isolation.enable = false` for that site.
- `cgi.fix_pathinfo` is `0` in every pool.
- Pools run with `UMask=0022` instead of nixpkgs' `0007`: files PHP creates
  (e.g. a WebP converter's copies) were `0660` and nginx answered 403 for
  them. Files already created that way stay `0660`:
  `chmod -R o+rX <root>/wp-content` once per site.
- `hardening.disableFileEdit` is `true`: the plugin and theme editors of
  wp-admin disappear (`DISALLOW_FILE_EDIT`, set by a must-use plugin). Set it
  to `false` for a site that uses them. `hardening.disableFileMods` (off) also
  forbids installing and updating from wp-admin.

Two directories were renamed, with no action needed: `<stateDir>/spool` is now
`<stateDir>/pending` (payloads waiting for the worker) and
`/var/lib/muelle-backup-spool` is now `/var/lib/muelle-backup-dumps` (a site's
database dump during a backup). The old, empty directories stay; remove them
when convenient. A job accepted just before the switch and not yet started
fails with a missing payload: resend it.

The pools restart on the switch. Check each site afterwards
(`journalctl -u phpfpm-<appName>` shows `open_basedir restriction in effect`).

## v4.5.0: executors and backup previews

New, off by default, and experimental: `services.muelle.executors`,
`services.muelle.agent` and `services.muelle.previews` (see
[Backup previews and executors](backup-previews.md)). Nothing changes until
you set them: no unit, user, vhost or config section is added. The payload and
the action are unchanged.

Two things differ even if you do not use them:

- `muelle-backup@`, `muelle-backup-orphan@`, `muelle-backup.timer` and the
  inventory units are now declared only when a site has backups; before, they
  existed (and idled) with `backups.destinations` alone. A host that only
  runs previews has destinations and no backed-up site.
- `muelle certs` is a new admin command.
- A host that only sets `agent.enable` (an executor) no longer needs
  `services.muelle.enable`; hosts that set both are unchanged.

## v4.x: caches and the output of `muelle inventory` and `muelle backups`

The inventories now follow one cache contract
([ADR 0002](../explanation/decisions/0002-derived-state.md)). No option
changes; the payload and the action are unchanged. What you may notice:

- **`muelle backups` is stricter.** `stale` and `age_seconds` are computed
  when you run it, and it also exits 1 when the backup inventory is missing
  or older than 26 hours. The backup inventory moves to
  `backups/inventory/<site>.json` and the repository sizes to
  `backups/repositories/<destination>.json`, in a new format; the old files
  are deleted by the next refresh. Right after the switch there is no
  inventory, so it exits 1 until the next backup or
  `systemctl start muelle-backups-inventory` (switching does not restart the
  one-shot units).
- **JSON shape.** In `muelle backups`, each site has a `cache` block
  (`generated_at`, `attempted_at`, `age_seconds`, `fresh`, `error`) and
  `destinations.<name>.last_time`; `destinations` (the repositories) is now a
  map by destination name, each with its own `cache` block, instead of
  `{generated_at, destinations}`. If a monitoring check parses this output,
  adapt it; checking the exit code needs no change.
- **`muelle inventory`:** static sites are read on each call and not cached
  (`inventory/<site>.json` is gone for them). A WordPress inventory that fails
  to refresh keeps its last good fields and adds `error`, instead of being
  replaced by `error` alone; its `cache` block says how old it is.
- **Listing and job status:** `/status/<id>` shows `success` or `failure` only
  after the listing already shows the result.

## v4.x: backups and `registerMysqlBackup`

muelle backs up its WordPress sites itself: see [Backups](backups.md). The
new options (`services.muelle.backups`, `services.muelle.wordpress.backup`,
`wordpress.sites.<name>.backup`) change nothing until
`services.muelle.backups.destinations` is set.

- `services.muelle.wordpress.registerMysqlBackup` (default `true`, adds each
  database to `services.mysqlBackup.databases`) is **deprecated** and will
  be removed in muelle 5 with `mkRemovedOptionModule`. It warns only when it
  has an effect: `services.mysqlBackup.enable` is true. Set it to `false`
  once your own backups no longer need those dumps (and drop them from
  `services.mysqlBackup.databases` if you listed them yourself).
- The config JSON gains `backups` and, per WordPress site, `backup`
  (`null` when off). The payload and the action are unchanged.

## v3.x to v4.0.0

Sites are now declared per kind, each kind under its own namespace
(`services.muelle.<kind>.sites`): static sites and, new, WordPress sites.
Renamed with no alias: evaluation fails with a message naming the new
option until the configuration is updated.

| v3                                   | v4                                          |
|--------------------------------------|---------------------------------------------|
| `services.muelle.sites.<name>`       | `services.muelle.static.sites.<name>`       |
| `services.muelle.previewVhost`       | `services.muelle.gateVhost`                 |
| `services.muelle.securityHeaders`    | removed: `services.muelle.headers`          |
| `sites.<name>.securityHeaders`       | removed: `static.sites.<name>.headers`      |

- Per-site options keep their names, including
  `static.sites.<name>.previewVhost`: only the global `previewVhost` is
  renamed, because it also gates the listing.
- `securityHeaders` (global and per site), deprecated since v3.2.0, is
  removed. Set `headers` (`name = value`; `null` drops one) instead; to send
  no headers at all, set each one to `null`.
- Site names are unique across kinds, and so are prod domains.
- The config JSON gains `kind` per site. The payload and the action are
  unchanged: workflows need no change.
- muelle now needs NixOS 26.11 or later.
- `services.muelle.wordpress.sites` is new and **experimental**: its
  options may change in minor releases until the stack it runs on (nginx,
  php-fpm, MariaDB) is split into reusable components. See
  [WordPress sites](wordpress.md), including how to move a site from a
  module of your own.
- What muelle expects from the host is now written down in
  [Host contract](../explanation/host-contract.md).

## v3.1.0 to v3.2.0

- Every vhost now also sends `Referrer-Policy: strict-origin-when-cross-origin`,
  `X-Frame-Options: DENY` and `Content-Security-Policy: frame-ancestors 'none'`.
  A site embedded in another site's iframe stops loading there: drop or relax
  them with `sites.<name>.headers` (see [Security model](../explanation/security.md#headers)).
  A site that sends its own `Content-Security-Policy` through `extraConfig`
  now sends two: move it to `sites.<name>.headers`.
- `securityHeaders` (global and per site) is deprecated in favour of
  `headers` and warns. While set, it replaces `headers` as before.
- `sites.<name>.immutablePaths` is new (see
  [Caching hashed assets](environments.md#caching-hashed-assets)).

## v3.0.0 to v3.1.0

- Nothing required. `sites.<name>.publicPreviewVhost` is new: settings
  added straight to `services.nginx.virtualHosts.muelle-apex-<site>` for
  public previews can move there.

## v2.2.0 to v3.0.0

- `sites.<name>.redirectFrom` is replaced by `sites.<name>.previewApex`, a
  single apex, with no alias: evaluation fails until it is renamed.
  `redirectFrom = [ "example.com" ]` becomes `previewApex = "example.com"`.
  Its vhost is now named `muelle-apex-<site>`.
- `sites.<name>.publicPreviews` serves next and previews on `previewApex`
  without the gate (see [Gating previews](previews.md#public-previews)).

## v2.0.0 to v2.2.0

- `services.muelle.previewVhostDefaults` is renamed to
  `services.muelle.previewVhost`
  ([#31](https://github.com/haztecaso/muelle/pull/31)), with no alias:
  evaluation fails until it is renamed.
- `prodBranches` defaults to `[ "main" ]`
  ([#28](https://github.com/haztecaso/muelle/pull/28)). Sites that deploy
  prod from another branch must list it, and sites that deploy prod from
  tags need `prodBranches = null`, since tag names are rejected
  ([#36](https://github.com/haztecaso/muelle/issues/36)).
- The action gained `action: announce` and `action: abort` (v2.2.0); they
  are optional, see [Following deploys in the listing](listing.md). An older
  host answers them with `invalid action`, which the action only warns about.
