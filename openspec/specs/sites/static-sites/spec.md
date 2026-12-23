# static-sites Specification

## Purpose

A static site is deployed from CI and served from the host. This spec says which hosts muelle declares for it, what visitors get from them, and which headers they carry. Who can open next and previews is specified with the preview environments.

## Requirements

### Requirement: The prod host is declared when a domain is set
The system SHALL declare, for a static site with a `domain`, an HTTPS-only vhost for that domain that serves the current release of the `prod` slot, and SHALL redirect plain HTTP to HTTPS.

#### Scenario: Site with a domain
- **GIVEN** the static site `site-a` with `domain = "site-a.test"` and a deployed prod release
- **WHEN** a visitor requests `https://site-a.test/`
- **THEN** the page of the current prod release is served, and a request over plain HTTP is redirected to HTTPS

### Requirement: The operator brings the prod host when no domain is set
The system SHALL declare no vhost for the prod environment of a static site that has no `domain`, and SHALL expose the read-only option `root` (the prod slot's current release) for the operator's own vhost; such a site needs `prodUrl` set by the operator.

#### Scenario: Site without a domain
- **GIVEN** a static site with no `domain` and `prodUrl = "https://site-c.test"`
- **WHEN** the host configuration is evaluated
- **THEN** no vhost exists for `site-c.test` and `root` is `<baseDir>/<site>/prod/current`

#### Scenario: Missing production URL
- **GIVEN** a static site with neither `domain` nor `prodUrl`
- **WHEN** the host configuration is evaluated
- **THEN** it fails because `prodUrl` is not set

### Requirement: The production URL defaults to the domain
The system SHALL use `https://<domain>` as the production URL of a static site with a `domain`, unless the operator sets `prodUrl`.

#### Scenario: Default and override
- **GIVEN** a static site with `domain = "site-a.test"`
- **WHEN** the operator leaves `prodUrl` alone
- **THEN** CI is told `https://site-a.test`, and when the operator sets `prodUrl = "https://www.site-a.test"`, then CI is told that instead

### Requirement: The prod host uses the site's certificate
The system SHALL serve the prod host with the certificate named by the site's `acmeHost`, which defaults to the site's `domain`, and the operator SHALL provide that certificate. The system SHALL refuse a site with a `domain` and an `acmeHost` of null, naming the site.

#### Scenario: Another certificate
- **GIVEN** the operator sets `acmeHost = "shared.test"` on a site
- **WHEN** the host configuration is evaluated
- **THEN** the prod vhost uses the certificate `shared.test`

#### Scenario: No certificate
- **GIVEN** a site with a `domain` and `acmeHost = null`
- **WHEN** the host configuration is evaluated
- **THEN** it fails naming the site

### Requirement: The prod host can be extended
The system SHALL append the site's `extraConfig` to the prod vhost and SHALL let the operator extend or override the vhost through the host's own definition of that domain.

#### Scenario: Extra configuration
- **GIVEN** the operator sets `extraConfig` on a site
- **WHEN** the host configuration is evaluated
- **THEN** its text is part of the prod vhost

### Requirement: Pages are found without extensions or trailing slashes
The system SHALL serve, on the prod, next and preview hosts, the file named by the URL, else the same name with `.html`, else the directory's index, and SHALL answer 404 for a URL that names neither a file nor a directory.

#### Scenario: Clean URLs
- **GIVEN** a release containing `about.html` and `blog/index.html`
- **WHEN** a visitor requests `/about` and `/blog/`
- **THEN** both pages are served

#### Scenario: Unknown path
- **GIVEN** a release without `missing.html`
- **WHEN** a visitor requests `/missing`
- **THEN** the answer is 404

### Requirement: A slot with no release answers 404
The system SHALL answer 404 on the host of an environment that has no current release, and SHALL not serve a removed preview.

#### Scenario: After teardown
- **GIVEN** a preview that has been torn down
- **WHEN** a visitor requests its host
- **THEN** the answer is 404

### Requirement: Prod access and error logs are per site
The system SHALL write the prod host's logs to `/var/log/nginx/<site>-error.log` and `/var/log/nginx/<site>-access.log`, and SHALL use the log format named by `accessLogFormat` for the access log when the operator sets it; the operator defines that format.

#### Scenario: Log format
- **GIVEN** the operator sets `accessLogFormat = "withHost"` and defines that format
- **WHEN** a visitor requests the prod host
- **THEN** the access log line uses it

### Requirement: Next and previews have a host under the host domain
The system SHALL serve the `next` and preview environments of a static site whose `envs` include them at their URL under the host domain, with the certificate `services.muelle.acmeHost`, marked `noindex, nofollow`, and SHALL NOT serve the `prod` slot there. A site restricted to `prod` SHALL get no such host.

#### Scenario: Next of a site
- **GIVEN** the host domain is `muelle.test` and `site-a` deploys to `next`
- **WHEN** a visitor requests `https://next-site-a.muelle.test/`
- **THEN** the next release is served with `X-Robots-Tag: noindex, nofollow`

#### Scenario: Prod slot name
- **GIVEN** the same host
- **WHEN** a visitor requests `prod-site-a.muelle.test`
- **THEN** the prod release is not served

#### Scenario: Site restricted to prod
- **GIVEN** `envs = [ "prod" ]` on `site-b`
- **WHEN** the host configuration is evaluated
- **THEN** no next or preview host under the host domain is declared for `site-b`

### Requirement: The host domain host serves the listing, the hooks and the status endpoint
The system SHALL serve the listing at the root of the host domain, with `/hooks/<site>` forwarded to the receiver and `/status/<id>` answered from the job's status file as JSON, all over HTTPS, and SHALL merge `gateVhost` and then `indexVhost` into that host, the hooks and the status endpoint being locations of their own.

#### Scenario: Gate on the listing
- **GIVEN** the operator gates `/` through `indexVhost`
- **WHEN** CI posts to `/hooks/site-a` and reads `/status/<id>`
- **THEN** both stay reachable and only the listing asks for credentials

### Requirement: Next and previews redirect from the site's apex
The system SHALL answer, on `next.<previewApex>` and `<hash>.<previewApex>` (eight hexadecimal characters) of a site that sets `previewApex`, with a 302 to the next or preview URL under the host domain keeping the request path and query, using the certificate named like the apex.

#### Scenario: Redirect
- **GIVEN** `previewApex = "site-a.test"` and host domain `muelle.test`
- **WHEN** a visitor requests `https://next.site-a.test/page?x=1`
- **THEN** the answer is a 302 to `https://next-site-a.muelle.test/page?x=1`

#### Scenario: Not a slot
- **GIVEN** the same site
- **WHEN** a visitor requests `https://other.site-a.test/`
- **THEN** the apex redirect does not answer it

### Requirement: A preview apex belongs to one site and public previews need one
The system SHALL refuse two static sites that set the same `previewApex`, and a static site that sets `publicPreviews` without a `previewApex`.

#### Scenario: Shared apex
- **GIVEN** two sites with `previewApex = "same.test"`
- **WHEN** the host configuration is evaluated
- **THEN** it fails saying two sites share the same `previewApex`

#### Scenario: Without an apex
- **GIVEN** `publicPreviews = true` and no `previewApex`
- **WHEN** the host configuration is evaluated
- **THEN** it fails saying `publicPreviews` needs `previewApex`

### Requirement: Static-site vhosts send security headers
The system SHALL send on the prod, next, preview and apex vhosts of static sites and on the host-domain vhost `Strict-Transport-Security: max-age=31536000` (without subdomains or preload), `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `X-Frame-Options: DENY` and `Content-Security-Policy: frame-ancestors 'none'`, and the operator SHALL be able to change or drop each through `services.muelle.headers` (a `null` value drops one).

#### Scenario: Default headers
- **GIVEN** no header options
- **WHEN** a visitor requests the prod host, a next host or an apex host of a static site
- **THEN** the five headers are present

#### Scenario: Dropping a header
- **GIVEN** the operator sets `services.muelle.headers.Strict-Transport-Security = null`
- **WHEN** a visitor requests a static site's host
- **THEN** that header is absent and the other four remain

### Requirement: Headers can be overridden per site
The system SHALL merge a static site's `headers` header by header over `services.muelle.headers` on its prod, next, preview and apex hosts, a `null` dropping one, and SHALL leave other sites unaffected.

#### Scenario: Allowing one framing origin
- **GIVEN** `site-a` sets `X-Frame-Options = null` and `Content-Security-Policy = "frame-ancestors https://partner.test"`
- **WHEN** a visitor requests any host of `site-a`
- **THEN** it carries that policy and no `X-Frame-Options`, while `site-c` still sends the defaults

### Requirement: The listing and the status endpoint send a strict policy
The system SHALL send, on the listing and on `/status/<id>`, a `Content-Security-Policy` that allows no scripts and only inline styles and `Referrer-Policy: no-referrer`, each once, together with the other headers of `services.muelle.headers`; the status endpoint is also `no-store`.

#### Scenario: One policy of each
- **GIVEN** default options
- **WHEN** a visitor requests the listing
- **THEN** there is exactly one `Content-Security-Policy` that starts with `default-src 'none'` and one `Referrer-Policy: no-referrer`

### Requirement: Immutable paths are cached for a year
The system SHALL send `Cache-Control: public, max-age=31536000, immutable` on the successful responses for files whose URL starts with one of a site's `immutablePaths`, on its prod, next and preview hosts and on its public preview apex hosts, and no `Cache-Control` for other URLs.

#### Scenario: Hashed asset
- **GIVEN** `immutablePaths = [ "/_astro/" ]`
- **WHEN** a visitor requests an existing `/_astro/a.css` on prod or next
- **THEN** the header is present together with the security headers

#### Scenario: Other URL
- **GIVEN** the same site
- **WHEN** a visitor requests `/`
- **THEN** no `Cache-Control` is sent

#### Scenario: Missing file
- **GIVEN** the same site
- **WHEN** a visitor requests `/_astro/missing.css`
- **THEN** the answer is 404 without a year-long cache header

#### Scenario: Another site
- **GIVEN** `site-c` sets no `immutablePaths`
- **WHEN** a visitor requests `/_astro/a.css` there
- **THEN** no `Cache-Control` is sent

### Requirement: Immutable paths must be prefixes
The system SHALL accept in `immutablePaths` only strings that start with `/`.

#### Scenario: Relative path
- **GIVEN** the operator sets `immutablePaths = [ "_astro/" ]`
- **WHEN** the host configuration is evaluated
- **THEN** it fails

### Requirement: Removed options fail with a pointer
The system SHALL fail the host configuration, with a message naming the replacement, when the operator sets the removed options `securityHeaders` (per site or for the host; use `headers`), `services.muelle.sites` (use `services.muelle.static.sites`) or `services.muelle.previewVhost` (use `gateVhost`).

#### Scenario: Old per-site option
- **GIVEN** the operator sets `static.sites.site-a.securityHeaders`
- **WHEN** the host configuration is evaluated
- **THEN** it fails saying it was removed and that `headers` replaces it
