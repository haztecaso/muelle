# wordpress-hosting Specification

## Purpose

What muelle declares for a WordPress site (an experimental kind): a vhost, a PHP pool and a database of its own, its logs, caching and inventory, and what it leaves to the operator. How the site is backed up is specified with the site backups.

## Requirements

### Requirement: Sites are declared with a domain and defaults derived from it
The system SHALL declare a WordPress site under `services.muelle.wordpress.sites.<name>` with a `domain` of at least two dot-separated labels, and derive from it the certificate `acmeHost` (the domain), the `root` (`/var/www/wordpress/<domain>`) and the `appName` (`wp` plus the second-to-last label of the domain, with each hyphen written as an underscore), each of which the operator may override.

#### Scenario: Defaults
- **GIVEN** a site on `www.blog.test`
- **WHEN** the operator sets nothing else
- **THEN** `acmeHost` is `www.blog.test`, `root` is `/var/www/wordpress/www.blog.test` and `appName` is `wpblog`

#### Scenario: Hyphen in the domain
- **GIVEN** a site on `my-shop.test`
- **WHEN** the operator sets nothing else
- **THEN** `appName` is `wpmy_shop` and the database has that name

#### Scenario: Hyphen in a chosen name
- **GIVEN** a site with `appName = "wp-a"`
- **WHEN** the host configuration is evaluated
- **THEN** it fails because the name is not accepted

#### Scenario: Name of a service account
- **GIVEN** the site `blog` with `appName = "muelle"`
- **WHEN** the host configuration is evaluated
- **THEN** it fails naming the site `blog` and the name

#### Scenario: Chosen name
- **GIVEN** a site on `shop.test` with `appName = "wpstore"`
- **WHEN** the host configuration is evaluated
- **THEN** the site's user, pool and database are named `wpstore`

### Requirement: appName is unique
The system SHALL accept only an `appName` of lowercase letters, digits and underscores that does not start with a digit, SHALL refuse two WordPress sites that share an `appName`, naming them, and SHALL refuse an `appName` that is the account of a service (`root`, `nobody`, `nginx`, `mysql` or `muelle`), saying which site.

#### Scenario: Clash
- **GIVEN** two sites whose domains give the same `appName`
- **WHEN** the host configuration is evaluated
- **THEN** it fails naming both sites and the shared `appName`

### Requirement: Each site has its own system user
The system SHALL create, for each WordPress site, a system user and a group named after `appName`, with the site's `root` as home and without creating that directory.

#### Scenario: User of a site
- **GIVEN** a site with `appName = "wpblog"`
- **WHEN** the host is activated
- **THEN** the user `wpblog` and the group `wpblog` exist and `root` was not created by muelle

### Requirement: Installing WordPress is left to the operator
The system SHALL NOT create the `root`, download or install WordPress, or create `wp-config.php`, and SHALL install wp-cli on the host when at least one WordPress site is declared.

#### Scenario: Empty root
- **GIVEN** a site whose `root` does not exist
- **WHEN** the host is activated
- **THEN** the vhost, pool and database exist and the operator must put WordPress in `root` as the site's user

### Requirement: The vhost serves the site over HTTPS
The system SHALL declare for each site an HTTPS-only vhost for its `domain` rooted at `root`, with the certificate `acmeHost`, PHP run through the site's own pool, `index.php` as the front controller for unknown paths, and compression of text responses.

#### Scenario: Site without wp-config.php
- **GIVEN** a site whose `root` holds WordPress but no `wp-config.php`
- **WHEN** a visitor requests `/wp-admin/setup-config.php` over HTTPS
- **THEN** WordPress's setup page is answered through PHP

### Requirement: Static assets and converted images are cached by browsers
The system SHALL send long expiry for `.js`, `.css`, `.ico`, `.avif`, `.svg`, `.woff` and `.woff2` files and 365 days, shareable by caches, for images under `wp-content`, serving a WebP or AVIF copy from `wp-content/uploads-webpc` when the visitor accepts the format and the copy exists, otherwise the original, with `Vary: Accept`. The site's `headers` are sent with them too.

#### Scenario: Browser accepting WebP
- **GIVEN** an image with a converted copy in `uploads-webpc`
- **WHEN** a browser that accepts `image/webp` requests it
- **THEN** the converted copy is served

#### Scenario: Site header on an image
- **GIVEN** the operator sets `headers = { X-Content-Type-Options = "nosniff"; }`
- **WHEN** a visitor requests an image under `wp-content`
- **THEN** that header is sent and `Cache-Control` does not say `private`

#### Scenario: Font
- **GIVEN** a `.woff2` file
- **WHEN** a visitor requests it
- **THEN** it is sent with a long expiry

### Requirement: Uploads are limited by maxUploadMB
The system SHALL limit request bodies of the vhost to `maxUploadMB` megabytes (default 50) and give the site's PHP pool the same upload and post limits.

#### Scenario: Raising the limit
- **GIVEN** the operator sets `maxUploadMB = 200`
- **WHEN** the host configuration is evaluated
- **THEN** the vhost and the pool accept 200 MB

### Requirement: Logs are per site
The system SHALL write the vhost's logs to `/var/log/nginx/<logFilePrefix>-error.log` and `/var/log/nginx/<logFilePrefix>-access.log`, with `logFilePrefix` defaulting to `appName`.

#### Scenario: Default prefix
- **GIVEN** a site with `appName = "wpstore"`
- **WHEN** the host configuration is evaluated
- **THEN** its error log is `/var/log/nginx/wpstore-error.log`

### Requirement: WordPress vhosts apply only the site's own headers
The system SHALL send on the pages of a WordPress vhost only the headers in the site's `headers` (none by default) and SHALL NOT apply `services.muelle.headers` to it, whose framing restrictions break wp-admin. This is the current behaviour of this experimental kind.

#### Scenario: Default
- **GIVEN** a site that sets no `headers`
- **WHEN** a visitor requests a page of it
- **THEN** `X-Frame-Options` is not sent

#### Scenario: Site header
- **GIVEN** the operator sets `headers = { X-Content-Type-Options = "nosniff"; }`
- **WHEN** a visitor requests a page of the site
- **THEN** that header is sent

### Requirement: Each site has its own PHP pool
The system SHALL run each site's PHP in a pool named `phpfpm-<appName>` as the site's user, reachable only through a socket that nginx can open, with opcache enabled, `cgi.fix_pathinfo` off, a dynamic process manager and a file creation mask that keeps new files world-readable.

#### Scenario: Pool socket
- **GIVEN** a site `wpblog`
- **WHEN** the host is activated
- **THEN** its pool runs as `wpblog` and only nginx can connect to its socket

### Requirement: Each site has its own database and user
The system SHALL enable MariaDB (the operator chooses its package) and create for each site a database and a user, both named after `appName`, with all privileges on that database only, authenticated through the unix socket as the site's system user, without a password.

#### Scenario: Access to the database
- **GIVEN** a site `wpwp`
- **WHEN** the system user `wpwp` runs the mysql client
- **THEN** it reaches database `wpwp`, and a user such as `nobody` cannot

### Requirement: Image sizes can be disabled
The system SHALL stop WordPress from generating the additional image sizes listed in `imageSizes.disable` (default none) for the site, without touching thumbnails that already exist.

#### Scenario: Two sizes
- **GIVEN** `imageSizes.disable = [ "1536x1536" "2048x2048" ]`
- **WHEN** a new image is uploaded
- **THEN** those sizes are not generated

### Requirement: A FastCGI page cache can be enabled
The system SHALL, when `caching.enable` is on, cache successful responses (and redirects unless `caching.excludeRedirects`) of PHP pages for `caching.time` (default 30 days), never cache a response that sets a cookie, bypass it for logged-in or commenting visitors, POST requests, query strings, wp-admin, feeds, `xmlrpc.php` and sitemaps, and mark responses with `X-FastCGI-Cache`.

#### Scenario: wp-admin
- **GIVEN** `caching.enable = true`
- **WHEN** a visitor requests a wp-admin page
- **THEN** `X-FastCGI-Cache: BYPASS` is sent

#### Scenario: Cache off
- **GIVEN** the default `caching.enable = false`
- **WHEN** a visitor requests the site
- **THEN** no `X-FastCGI-Cache` header is sent

#### Scenario: Response that sets a cookie
- **GIVEN** `caching.enable = true` and a page whose response sets a cookie
- **WHEN** two visitors request it
- **THEN** neither receives a cached copy and the second does not receive the first one's cookie

### Requirement: The page cache is purged from the host only
The system SHALL expose `/purge/<path>` (only when the path of the request starts with `/purge/`) and `/purgeall` on a site with caching, answering 403 unless the request comes from the loopback addresses (`127.0.0.1`, `::1`) or from the server's own address.

#### Scenario: Remote purge
- **GIVEN** a site with caching
- **WHEN** a remote client requests `/purgeall`
- **THEN** the answer is 403

#### Scenario: Local purge
- **GIVEN** a cached page
- **WHEN** the host itself requests `/purge/<path>` from `127.0.0.1`
- **THEN** the page is dropped from the cache

#### Scenario: Local purge over IPv6
- **GIVEN** a cached page
- **WHEN** the host itself requests `/purge/<path>` from `::1`
- **THEN** the page is dropped from the cache

#### Scenario: Path that only contains purge
- **GIVEN** a site with caching
- **WHEN** a remote client requests `/blog/purge/2026`
- **THEN** the request is served as any other page of the site, not answered 403

### Requirement: Site inventory comes from the site helper
The system SHALL report, for each WordPress site, through its site helper, the core version and pending core updates, the plugins and themes with their status, version and available update, the database size, the disk use of the root and the result of the core checksum check, reporting a failing section in place with an `error` and the other sections regardless.

#### Scenario: A failing section
- **GIVEN** the listing of themes fails
- **WHEN** the inventory is collected
- **THEN** the themes section carries an error and the plugins, database size and disk use are still reported

#### Scenario: Plugins are not run
- **GIVEN** a broken plugin
- **WHEN** the inventory is collected
- **THEN** the plugin is listed from its files and is not loaded

### Requirement: The helper offers fixed actions for backups
The system SHALL offer, in the helper of a WordPress site, the actions `maintenance` (with exactly the parameter `state`: `status`, `on` or `off`), `dump` and `cleanup` (without parameters), and refuse `dump` and `cleanup` when the site has no backups.

#### Scenario: Bad state
- **GIVEN** the action `maintenance` with a state other than `status`, `on` or `off`
- **WHEN** the helper receives it
- **THEN** it answers an error

#### Scenario: Site without backups
- **GIVEN** a site without the backup capability
- **WHEN** `dump` is requested
- **THEN** the answer is an error saying backups are not enabled for this site

### Requirement: Registration with the host's mysqlBackup is deprecated
The system SHALL add each site's database to `services.mysqlBackup.databases` unless `services.muelle.wordpress.registerMysqlBackup` is off (default on, deprecated), and warn about the option only when sites exist and `services.mysqlBackup` is enabled.

#### Scenario: Warning
- **GIVEN** a WordPress site and `services.mysqlBackup.enable = true`
- **WHEN** the host configuration is evaluated
- **THEN** a warning says `registerMysqlBackup` is deprecated

#### Scenario: Quiet
- **GIVEN** the operator sets `registerMysqlBackup = false`
- **WHEN** the host configuration is evaluated
- **THEN** there is no such warning
