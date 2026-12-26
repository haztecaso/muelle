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
- php-fpm pools run with nixpkgs' default `pkgs.php` and `UMask=0022`, so
  nginx (another user) can read what PHP creates.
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
- muelle sets `wp-config.php` in each site's `root` to mode `0600` with a
  unit that runs as the site's user (`muelle-wp-config-<appName>`: at boot,
  when it changes and daily), whoever owns the directories above `root`.
  The file must belong to the site's user (otherwise the unit fails) and
  not be a symlink. Nothing else on the host may need to read it (a deploy tool or backup running as
  another user must use the site helper or root). Roots of different
  sites should not be nested: each pool's unit hides the other sites'
  roots (`InaccessiblePaths`) and PHP is limited to its own
  (`open_basedir`).
- wp-cli (`pkgs.wp-cli`) is installed on the host and on the site
  helper's PATH. The helper runs it as the site's user, with the root
  read-only and outbound network allowed (update checks reach
  api.wordpress.org). `root` must not be under `/home`: the helper runs
  with `ProtectHome`.
- A oneshot unit per site (`muelle-wp-mu-plugins-<appName>`), run as the
  site's user at boot, every hour and when its options change, links muelle's
  must-use plugins from the nix store into `<root>/wp-content/mu-plugins`
  (creating the directory when `<root>/wp-content` exists). It assumes
  `<root>/wp-content` is writable by the site's user, and fails visibly when it
  is not. Plugins of the same name that are not links into the store are
  replaced; others are left alone. When it changes them, a separate step as
  root empties the site's FastCGI cache directory
  `/var/cache/nginx/<appName>`, which nginx owns.

## Backups

Only with `services.muelle.backups.destinations` set (otherwise muelle makes
no backups and assumes nothing of this section):

- borg is installed by muelle (`pkgs.borgbackup`); the host provides the
  repositories, initialised by the operator. A remote repository's host key
  is in the host's `known_hosts` (muelle runs ssh with `BatchMode`).
- `passphraseFile` and `sshKeyFile` exist, readable by root, when
  `muelle-backup.service` starts; systemd passes them to the unit as
  credentials.
- The system group `muelle-site` is free (muelle creates it). It authorizes the
  site helper sockets: `muelle` and `muelle-backup` are its members, so the
  backup user no longer belongs to `muelle` and cannot reach the agent or the
  preview daemon. If you put other users in `muelle` so that they reach a site
  helper, add them to `muelle-site` instead.
- The system user and group `muelle-backup` are free. The unit runs as that
  user and reads every site's `root` through `CAP_DAC_READ_SEARCH`; it
  writes only to `<stateDir>/backups` and `/var/lib/muelle-backup` (borg's
  cache). A repository at a local path must be writable by the unit
  (`ReadWritePaths` of `systemd.services.muelle-backup`, of
  `"muelle-backup@"`, `"muelle-backup-orphan@"` and `muelle-backups-inventory`).
- `services.mysql.package` provides `mysqldump`/`mariadb-dump`, which
  `wp db export` runs in the helper of a WordPress site, as the site's user,
  with the credentials of `wp-config.php` (a password or the unix socket). A
  dump that takes longer than `services.muelle.siteHelper.dumpTimeoutSec`
  (one hour by default) is stopped by the helper, which cleans up and answers a
  timeout: raise it for large databases. Every other helper request is
  bound by `timeoutSec`. The helper also has `which`, with
  which wp-cli detects MariaDB and runs `mariadb-dump` instead of the
  deprecated `mysqldump` alias.
- The helper of a backed-up WordPress site may write to the site's `root`
  (wp-cli's maintenance mode writes `.maintenance` there) and to its dump directory,
  `/var/lib/muelle-backup-dumps/<site>`, where the database dump waits for the
  backup. Other helpers stay read-only.
- To keep a compromised web host from deleting its own backups, give the
  host an append-only key (`borg serve --append-only --restrict-to-path` in
  the repository's `authorized_keys`), set `prune = "external"` and prune
  from a trusted machine. With borg 1.x, a later prune with a full-access
  key makes the deletions of an append-only session permanent: check the
  repository's transaction log first.

## Executors and the agent

Only with `services.muelle.agent.enable` (otherwise muelle runs no agent). An
executor host does not need `services.muelle.enable`: with the agent alone it gets
the `muelle` and `muelle-backup` users, the state directories, the config and the
admin CLI, and no webhook, vhost or site.

- The system user and group `muelle` exist (muelle creates them) and the
  agent's unit runs as that user. `/run/muelle` is created by systemd.
- With `agent.listen`, the host's firewall lets the main host reach that port
  (muelle opens none), and `agent.certFile`, `keyFile` and `clientCertFile` are
  files outside the Nix store, readable by the `muelle` user. The same holds on
  the main host for `executors.<name>.certFile`, `keyFile` and `serverCertFile`.
- When nginx uses those keys (`agent.previews.dataListen` on an executor, the
  pinned `proxy_ssl_*` of a remote executor on the main host), the key is also
  readable by the `nginx` group: `nginx -t` runs as the `nginx` user before it
  starts. With agenix that is `group = "nginx"; mode = "0440"`.
- An executor that serves previews restores from the borg repositories itself,
  so it has its own `passphraseFile` and `sshKeyFile` (decryptable by that
  host), as in the backups section above.
- Clocks agree within `agent.maxSkew` seconds: the agent refuses a job whose
  timestamp is farther from its own clock.
- Pinned certificates are valid until their expiry date; rotating them is the
  operator's job.

## Backup previews

Only with `services.muelle.agent.previews.enable`, on the executor host
(experimental):

- The kernel offers FUSE (`/dev/fuse`) and overlayfs, and the host runs systemd
  with cgroup v2 (`PrivateNetwork`, `RuntimeMaxSec`, template units). No setuid
  `fusermount` is needed: the mount unit holds `CAP_SYS_ADMIN` only.
- borg is a version with `--bypass-lock` (1.2 or later; muelle installs
  `pkgs.borgbackup`) and `mount` support (FUSE bindings, as nixpkgs builds it).
- The host has the backup `destinations` and their secrets (the same options and
  credentials as for backups, `muelle-backup` user included), because the archive
  is mounted on that host. A host that only runs previews needs `destinations`
  and no backed-up site, and it does not need to be a muelle host
  (`services.muelle.enable`).
- The system user and group `muelle-preview` are free. Everything of a preview
  is under `/var/lib/muelle-preview` (writable layers and databases: space for
  what WordPress writes while the preview lives, plus its database) and
  `/run/muelle/preview`.
- MariaDB, PHP and nginx for previews are their own packages
  (`agent.previews.mariadbPackage`, `phpPackage`, `nginxPackage`), apart from the
  host's. `services.mysql` is not used and no host database is touched.
- With `agent.previews.dataListen`, `services.nginx` is enabled and the host's
  firewall lets the main host reach that port.

On the main host, with `services.muelle.previews.enable`:

- `acmeHost` covers `*.<domain>` (as for the other previews): a preview is
  served at `<label>.<domain>`.
- The main host's nginx reaches the previews: the sockets under
  `/run/muelle/preview` when the executor is this host (the `nginx` user must be
  in the `nginx` group, which it is by default), or `executors.<name>.dataAddress`.
  For an executor on another host that name is a DNS name in the agent
  certificate's SAN (`muelle certs --host`).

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
