+++
title = "nginx: security headers and preview isolation"
type = "idea"
origin = "manual"
created = 2026-11-04
labels = [
    "documentation",
    "enhancement",
]
github = 20
prs = [
    27,
]
closed = "implemented"
closed_at = 2026-11-04
+++

Two related gaps in the nginx side of the module.

## Security headers

The vhosts muelle declares (prod, next/preview, the `domain` vhost with hooks/status/listing) only get `forceSSL`. None sends `Strict-Transport-Security` or `X-Content-Type-Options: nosniff`.

Proposal: add both by default (HSTS without `includeSubDomains`/`preload`, since the apex may not be ours), overridable through `extraConfig` / `previewVhost` / `indexVhost`. A strict CSP fits the listing page (no scripts, inline style only); prod/previews are the site's business.

## Preview isolation

With the default `previewVhostDefaults = { }`, next and every preview are public, and their content comes from any branch. All of them live under `*.<domain>`, so they are same-site with each other, with `/status/` and with the listing:

- preview JavaScript can set cookies for `<domain>` (cookie tossing), e.g. interfering with an auth gate's session cookie;
- if the auth gate's cookie is scoped to `.<domain>` (shared across previews for single sign-on), every preview gets credentialed same-site requests to every other preview and to the listing.

Proposal (docs first):

- README: recommend gating next/previews, with host-only cookies; note that preview content should be treated as untrusted.
- Consider a separate registrable domain for previews (as GitHub Pages / Netlify do with their own public-suffix domains) if hosting untrusted branches.
