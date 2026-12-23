## MODIFIED Requirements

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
