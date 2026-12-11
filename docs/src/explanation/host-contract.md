# Host contract

What muelle assumes from the host it runs on and does not set up itself.
The operator's configuration provides all of it; muelle only reads it
through options. Every change that adds an assumption updates this page.

## NixOS, nginx and systemd

- The host runs NixOS 26.11 or later and imports
  `inputs.muelle.nixosModules.default`.
- nginx is managed by NixOS (`services.nginx`), and enabled by the
  operator. muelle adds virtual hosts and `appendHttpConfig` to it but
  leaves the rest of nginx alone. A log format named in `accessLogFormat`
  must be defined elsewhere.
- systemd runs the units muelle declares (`webhook.service`,
  `muelle-prune.timer`, `muelle-index.timer`, `muelle-inventory.timer`, with backups
  `muelle-backup.timer` and `muelle-backups-inventory.timer`, and per site
  with a helper `muelle-site-<name>.socket`) and creates its directories through
  tmpfiles. The webhook daemon listens on `127.0.0.1:<port>`, which must be
  free; helper sockets live in `/run/muelle/site/`.
- The clock is synchronised: payload timestamps may differ from it by at
  most `maxSkew` seconds.

## WordPress sites

With any `wordpress.sites`:

- muelle enables MariaDB (`services.mysql.enable`) but the host picks its
  package (`services.mysql.package`, e.g. `pkgs.mariadb`) and settings.
  Each site's database user authenticates through the unix socket as the
  site's system user.
- php-fpm pools run with nixpkgs' default `pkgs.php`.
- nginx is built with the brotli module, and with `caching.enable` also
  cache-purge (`services.nginx.additionalModules`), so the host's nginx
  package must accept them. Cached pages go to `/var/cache/nginx/<appName>`.
- While `services.muelle.wordpress.registerMysqlBackup` is true
  (**deprecated**, default; removed in muelle 5), each site's database is
  added to `services.mysqlBackup.databases`; the host enables and
  configures `services.mysqlBackup` itself.
- WordPress itself (core, `wp-config.php`, plugins, uploads) lives in the
  site's `root` and is managed by the operator. muelle does not create
  `root` nor install WordPress.
- System users and groups named after each site's `appName` are free.
- wp-cli (`pkgs.wp-cli`) is installed on the host and on the site
  helper's PATH. The helper runs it as the site's user, with the root
  read-only and outbound network allowed (update checks reach
  api.wordpress.org). `root` must not be under `/home`: the helper runs
  with `ProtectHome`.

## Backups

Only with `services.muelle.backups.destinations` set (otherwise muelle makes
no backups and assumes nothing of this section):

- borg is installed by muelle (`pkgs.borgbackup`); the host provides the
  repositories, initialised by the operator. A remote repository's host key
  is in the host's `known_hosts` (muelle runs ssh with `BatchMode`).
- `passphraseFile` and `sshKeyFile` exist, readable by root, when
  `muelle-backup.service` starts; systemd passes them to the unit as
  credentials.
- The system user and group `muelle-backup` are free. The unit runs as that
  user and reads every site's `root` through `CAP_DAC_READ_SEARCH`; it
  writes only to `<stateDir>/backups` and `/var/lib/muelle-backup` (borg's
  cache). A repository at a local path must be writable by the unit
  (`ReadWritePaths` of `systemd.services.muelle-backup`, of
  `"muelle-backup@"`, `"muelle-backup-orphan@"` and `muelle-backups-inventory`).
- `services.mysql.package` provides `mysqldump`/`mariadb-dump`, which
  `wp db export` runs in the helper of a WordPress site, as the site's user,
  with the credentials of `wp-config.php` (a password or the unix socket). A
  dump that takes longer than `services.muelle.siteHelper.timeoutSec` is
  stopped: raise it for large databases. The helper also has `which`, with
  which wp-cli detects MariaDB and runs `mariadb-dump` instead of the
  deprecated `mysqldump` alias.
- The helper of a backed-up WordPress site may write to the site's `root`
  (wp-cli's maintenance mode writes `.maintenance` there) and to its spool,
  `/var/lib/muelle-backup-spool/<site>`, where the database dump waits for the
  backup. Other helpers stay read-only.
- To keep a compromised web host from deleting its own backups, give the
  host an append-only key (`borg serve --append-only --restrict-to-path` in
  the repository's `authorized_keys`), set `prune = "external"` and prune
  from a trusted machine. With borg 1.x, a later prune with a full-access
  key makes the deletions of an append-only session permanent: check the
  repository's transaction log first.

## Certificates and DNS

muelle declares no ACME certificates and no DNS records; it only names
certificates in `useACMEHost`:

- `acmeHost`: a `security.acme.certs` entry covering `domain` and
  `*.<domain>`, with wildcard DNS for `*.<domain>` pointing at the host
  (next and previews are served at `<slot>-<site>.<domain>`).
- Per static site with a `domain`: the cert named by its `acmeHost`
  (default: the domain itself).
- Per static site with a `previewApex`: a cert of the same name covering
  `*.<apex>`, with wildcard DNS for it.
- Per WordPress site: the cert named by its `acmeHost` (default: its
  `domain`), with DNS for the domain.

## The gate

`gateVhost` and `indexVhost` are the operator's: muelle merges them into
the vhosts it declares and does not know what they do. They must protect
`location /` only. `/hooks/` and `/status/` are separate locations of the
`domain` vhost and stay reachable from CI; a gate that covers them breaks
every deploy. See [Gating previews](../guides/previews.md).

## Network

- The `domain` vhost is reachable from CI runners over HTTPS.
- The host reaches `artifactUrlBase` (the GitHub API by default) over HTTPS
  to download artifacts.

## Secrets

Each site deployed from CI has a `secretFile` that exists on the host when
the webhook unit starts (e.g. an agenix secret). systemd reads it through
`LoadCredential`, so it can stay root-only.

## Admin CLI

The `muelle` wrapper runs as the `muelle` user: directly as root, and
through `sudo -u muelle` for other users, who need that permission.
