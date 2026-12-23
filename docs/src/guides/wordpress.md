# WordPress sites

> **Experimental.** `services.muelle.wordpress.sites` may change in minor
> releases until the stack it runs on (nginx, php-fpm, MariaDB) is split
> into reusable components. Changes are listed in the
> [Upgrade notes](upgrading.md).

WordPress sites are not deployed from CI. muelle declares where each one
runs; WordPress itself lives in the site's `root` and is managed from
wp-admin or with wp-cli, which muelle installs.

```nix
{ pkgs, ... }:
{
  services.mysql.package = pkgs.mariadb;   # the host picks MariaDB
  services.mysqlBackup.enable = true;      # optional: muelle adds each database

  services.muelle.wordpress.sites.blog = {
    domain = "blog.example.org";   # nginx vhost, HTTPS only
    # acmeHost = "example.org";    # default: domain
    # appName = "wpblog";          # default: "wp" + second-to-last label of domain
    # root = "/var/www/wordpress/blog.example.org";   # default
    maxUploadMB = 200;             # nginx and PHP upload limit (default 50)
    caching.enable = true;         # nginx FastCGI page cache
  };
}
```

## What muelle declares per site

- A system user and group named `appName`, with `root` as home. It runs the
  site's php-fpm pool (`phpfpm-<appName>.service`) and owns its database.
- A MariaDB database and user named `appName`. The user authenticates
  through the unix socket as the system user, so `wp-config.php` needs no
  password: `DB_NAME` and `DB_USER` are `appName`, `DB_PASSWORD` is empty
  and `DB_HOST` is `localhost:/run/mysqld/mysqld.sock`.
- The database in `services.mysqlBackup.databases` (deprecated:
  `registerMysqlBackup`; muelle's own [backups](backups.md) replace it).
- The nginx vhost at `domain`: PHP through the pool, `try_files` for
  permalinks, gzip and brotli, denied access to `wp-config.php`,
  `readme.html`, `license.txt`, PHP files under `uploads/` and backup files,
  long expiry for static assets, and WebP/AVIF variants from
  `wp-content/uploads-webpc/` when the browser accepts them (written by the
  Converter for Media plugin). Logs go to
  `/var/log/nginx/<logFilePrefix>-{error,access}.log` (default prefix:
  `appName`).

- `wp-config.php` of each site, set to mode `0600` and owned by the site's
  user by `muelle-wp-config-<appName>.service`, which runs as that user: it
  holds the keys and salts (and a password, if the site has one), and the
  pools of other sites could otherwise read or rewrite it. The unit runs at
  boot, when it changes and daily, so a plugin or a restore that loosens the
  mode is corrected (`systemctl start` it to do it now). A file that does not
  exist is left alone; one the site's user does not own, or a symlink, makes
  the unit fail (`systemctl --failed`): fix its owner as root. A
  `wp-config.php` one directory above `root` is not covered.

With `caching.enable`, nginx caches PHP responses for `caching.time`
(default 30 days), except POST requests, requests with a query string,
wp-admin, feeds, sitemaps and logged-in users or commenters. Responses
carry `X-FastCGI-Cache` (`HIT`, `MISS`, `BYPASS`). A plugin such as Nginx
Helper purges it through `/purge/<path>` and `/purgeall`, which only answer
requests from the host itself.

Unlike other vhosts muelle declares, WordPress vhosts do not send
`services.muelle.headers`, whose `X-Frame-Options: DENY` breaks wp-admin.
Add headers per site with `headers` (`name = value`).

## Hardening

Everything muelle does to protect a site is under `hardening`, per site.

### Hide users (`hardening.hideUsers`)

Default `true`. Anonymous visitors cannot list users: `/wp-json/wp/v2/users`,
`?rest_route=/wp/v2/users`, `?author=N` (which redirects to
`/author/<login>/`, leaking the login) and the core sitemap of authors answer
404. Logged-in users see no difference. The rest of the REST API stays open:
themes, form plugins and oEmbed use it without a session.

A unit, run as the site's user, links this must-use plugin from the nix
store into `wp-content/mu-plugins` at boot, every hour and when the options
change, so a deleted or edited link is restored within the hour (and so is
WordPress installed after the boot), and removed again if the option is turned
off. When it changes anything it also empties the site's page cache
(`caching.enable`): without that, nginx keeps serving the cached `200` of
`/wp-json/wp/v2/users` for as long as `caching.time`.

### File edits and mods (`hardening.disableFileEdit`, `hardening.disableFileMods`)

A stolen admin session is one of the shortest ways to run PHP on a site: edit
a plugin in wp-admin, or install one. Two options close those paths, with a
must-use plugin that defines the WordPress constants (a `wp-config.php` that
defines them itself wins):

- `disableFileEdit` (default `true`, `DISALLOW_FILE_EDIT`): the plugin and
  theme editors disappear from wp-admin. Installing and updating from
  wp-admin keeps working.
- `disableFileMods` (default `false`, `DISALLOW_FILE_MODS`, which includes the
  above): wp-admin can no longer install, update or delete plugins, themes or
  core, and WordPress's own automatic updates stop. Nobody updates the site
  unless you do, as the site's user (`sudo -u <appName> wp --path=<root>
  plugin update --all`); wp-cli is not affected by the constant. Plugins and
  themes that update through their own license (premium ones) cannot be
  updated from wp-admin either, so check which ones the site has first.

`disableFileMods` is off because muelle does not update sites yet. When it
does (see [#64](https://github.com/haztecaso/muelle/issues/64)), the
constant will be the natural setting for the sites it updates.

Neither stops code that already runs in the pool, which can write the files
of `root` directly.

### Isolation between sites (`hardening.isolation`)

Sites share the host, so a vulnerable plugin in one must not reach the
others. With `hardening.isolation.enable` (the default) each site's php-fpm
pool:

- may only access the site's `root`, `/tmp` (private to the pool's unit)
  and `/nix/store` (PHP's `open_basedir`);
- runs in a unit where the roots of the other sites are inaccessible, so
  not even a program started by PHP can read them;
- listens on a socket (`0660`) only nginx can open;
- does not execute `image.jpg` for a request to `/uploads/image.jpg/x.php`
  (`cgi.fix_pathinfo = 0`).

If a plugin needs another path (a shared library, a directory outside
`root`), add it with `hardening.isolation.openBasedir`. To forbid running
programs, list the functions the site does not need in
`hardening.isolation.disableFunctions` (`exec`, `passthru`, `proc_open`,
`shell_exec`, `system`); it is empty by default because some plugins use
them. `hardening.isolation.enable = false` restores the previous behaviour
for a site. A plugin that stops working after the upgrade shows
`open_basedir restriction in effect` in the pool's journal
(`journalctl -u phpfpm-<appName>`).

Files in `root` are still owned by the site's user, which PHP can write:
that is what lets wp-admin update core and plugins. See the
[Host contract](../explanation/host-contract.md#wordpress-sites).

## Image sizes

`imageSizes.disable` (default none): sizes WordPress stops generating, e.g.
`[ "1536x1536" "2048x2048" ]`, which core adds and many themes never use.
Thumbnails already on disk stay. A generated must-use plugin, linked like the
one of `hardening.hideUsers`, does it.

## Installing WordPress

muelle does not create `root` nor install WordPress. As root, for a new
site:

```sh
install -d -o wpblog -g wpblog /var/www/wordpress/blog.example.org
cd /var/www/wordpress/blog.example.org
sudo -u wpblog wp core download
sudo -u wpblog wp config create --dbname=wpblog --dbuser=wpblog \
  --dbhost=localhost:/run/mysqld/mysqld.sock --skip-check
```

then open `https://blog.example.org/` to finish the setup.

## Backups

With `services.muelle.backups.destinations` set, muelle backs each site up
(files and database in one archive). See [Backups](backups.md).

## Inventory

`muelle inventory <site>` reports the site's WordPress core version and
pending updates, its plugins and themes with their updates, the size of its
database and of its root, and whether core files match WordPress's
checksums. muelle collects it through the site helper, as the site's user,
caches it in `/var/lib/muelle/inventory/<site>.json` and refreshes it daily
(a read of one older than 26 hours collects it again); `--refresh` collects
it now. If a collection fails, the last good one stays, with the error. A part that fails (for instance the update
check without network access) carries its own `error` and does not stop the
rest. The helper's limits are `services.muelle.siteHelper.*`.

## Moving a site from a module of your own

Keep the names the site already has, so the user, database, pool and
logs stay the same: set `appName` (and `root`, `logFilePrefix`) to the
values your module used. Site names are unique across kinds, so a
WordPress site cannot share its attribute name with a static site. Build
the system before and after and compare the generated
`/etc/nginx/nginx.conf`, the `phpfpm-*` units and the MariaDB setup before
switching.
