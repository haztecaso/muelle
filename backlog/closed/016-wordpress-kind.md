+++
title = "WordPress kind"
type = "idea"
origin = "manual"
created = 2026-12-10
labels = [
    "roadmap",
]
github = 52
prs = [
    72,
]
closed = "implemented"
closed_at = 2026-12-10
+++

## Context and goal

Add a `wordpress` kind: `services.muelle.wordpress.sites.<name>`. It is a port, with **exact parity**, of a WordPress module that already runs in production on the author's host: nginx vhost, php-fpm pool, MariaDB database and user, `mysqlBackup` entry, system user. Status: **decided**, part of phase 1.

Blocked by [[015]].

## Design

`nix/modules/wordpress/{default,vhost,php,db}.nix`:

- Options: `domain` (was `host`), `root` (default `/var/www/wordpress/<domain>`), `appName` (default `wp<basename>`: user, database and pool name), `logFilePrefix` (default `appName`), `acmeHost`, `maxUploadMB`, `caching.{enable,time,excludeRedirects}`.
- vhost: forceSSL, gzip and brotli, PHP via the pool upstream, deny rules (wp-config, PHP in uploads, backup files), static asset expiry, WebP/AVIF serving for the Converter for Media plugin (`uploads-webpc/`), optional FastCGI cache with `cache-purge` locations restricted to local addresses.
- php-fpm pool per site, running as the site user; opcache settings; upload limits.
- MariaDB `ensureDatabases`/`ensureUsers` (unix_socket auth), `mysqlBackup.databases`.
- Registry entry with `capabilities = [ "inventory" ]` (inventory itself arrives with the site helper).
- Python side: `muelle/kinds/wordpress.py`. No `components/` layer yet (ADR 0001), but keep mysql/php logic separable from WordPress logic where it costs nothing.
- `host-contract.md`: add the MariaDB and php-fpm assumptions.

Fixes to the original module go in **separate commits after parity**: unescaped regexes (`~ .php$`, `~* .(js|css|ico)$`, `wp-.*.php`), `phpEnv.PATH` using the pool's PHP, wrong `accessLogFile` description.

## Verification

- Eval tests: vhost shape, pool, mysql, registry.
- VM subtest: WordPress site with core copied from `pkgs.wordpress`, GET 200 through nginx.
- Parity on a real host: build the system before and after, diff the generated `nginx.conf`, `phpfpm-*` units, mysql ensure and mysql-backup.


## Stability

Ship the WordPress kind as **experimental** in v4: its options may change in minor releases until the stack-components work ([[030]]) settles their shape. Document this in the option descriptions and in `upgrading.md`, so reshaping it does not force a v5.

## Comments

### 2026-12-10T14:29:50Z

Notes from [[015]] (merged in PR #70) that shape this issue:

- **Registering sites:** the WordPress module adds its sites to `services.muelle.registryEntries` (a list; `services.muelle.registry` is the read-only view by name). Each entry: `name`, `kind = "wordpress"`, `domain`, `prodUrl`, `capabilities`, `ci` (null when not deployed from CI). See `nix/modules/static/default.nix` for the static kind's registration.
- **Capabilities** are an enum in `core/registry.nix` with only `deploy` so far. A WordPress site without CI deploys has `capabilities = [ ]` and gets no hook, credential, directory or config JSON entry. Any new capability (e.g. for the site helper in [[017]]) is a core change.
- **Uniqueness is already checked across kinds:** site names and prod domains, with messages naming `services.muelle.<kind>.sites.<name>`. Name validation (`[a-z0-9][a-z0-9-]*`, not `prod`/`next`) also applies to WordPress sites.
- **No `core/site-common.nix` yet:** with only one kind there was nothing to share. If WordPress shares options with static (e.g. `headers`, log paths), extract them here.
- **Headers:** `securityHeaders` is gone in v4; per-site headers are `headers` (name = value, null drops one), merged over `services.muelle.headers`.
- **Upgrade notes:** the v4 section of `docs/src/guides/upgrading.md` exists; this issue adds the experimental status of the WordPress kind there.
- **Host contract:** `docs/src/explanation/host-contract.md` exists; add MariaDB/PHP-FPM assumptions to it.

### 2026-12-10T15:00:34Z

Implemented in PR #72. Departures from the text above:

1. **No Python side here.** `muelle/kinds/wordpress.py` moves to [[017]], together with the code that reads WordPress sites (decided with the maintainer).
2. **No security headers on WordPress vhosts**, for parity: they do not merge `services.muelle.headers`, whose `X-Frame-Options: DENY` breaks wp-admin. Per-site `headers` (default `{}`) adds them by hand. Follow-up in [[033]].
3. **`acmeHost` defaults to `domain`**, like static sites; the original module defaulted to the last two labels of the host.
4. **Kept from the original:** read-only `errorLogFile` / `accessLogFile`. **Added checks:** unique `appName`, `appName` restricted to a valid user/database name, `domain` with at least two labels.
5. **NixOS 26.11 required:** the pool uses php-fpm's attrset `phpOptions`, which 26.05 does not accept; muelle's flake moves to `release-26.11`.
6. **One more fix than listed, a security one:** NixOS sorts regex locations by name, so `~ .php$` came before the deny rules and PHP files under `uploads/` (and `wp-config.php`) reached php-fpm. The deny locations now have priority 900.
