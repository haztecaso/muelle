+++
title = "Security headers for WordPress vhosts"
type = "idea"
origin = "manual"
created = 2026-12-10
github = 71
+++

## Context

The WordPress kind ([[016]]) ports an existing module with exact parity, so its vhosts send no security headers: unlike every other vhost muelle declares, they do not merge `services.muelle.headers`. Each WordPress site has its own `headers` option (default `{}`) to add them by hand.

The muelle defaults cannot apply as they are: `X-Frame-Options: DENY` and `Content-Security-Policy: frame-ancestors 'none'` break wp-admin features that frame the site from the same origin (customizer, previews).

## Proposal

- WordPress vhosts merge `services.muelle.headers`, with kind-level overrides that fit WordPress: `X-Frame-Options: SAMEORIGIN` and `Content-Security-Policy: frame-ancestors 'self'`.
- Per-site `headers` stays as the override, as for static sites.
- Check that HSTS without `includeSubDomains` is fine for every WordPress site, and whether plugins that send their own headers end up with duplicates.

## Open decisions

- Whether this lands as a default change in a v4.x minor (the WordPress kind is experimental in v4) or behind an option first.
- Test plan: wp-admin customizer, block editor previews, embeds.

## Verification

Eval tests on the WordPress vhost headers; VM test checks the headers on a WordPress site and that wp-admin still loads.
