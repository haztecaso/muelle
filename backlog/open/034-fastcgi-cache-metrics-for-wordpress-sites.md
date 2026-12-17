+++
title = "FastCGI cache metrics for WordPress sites"
type = "idea"
origin = "manual"
created = 2026-12-10
labels = [
    "roadmap",
]
github = 73
+++

## Context and goal

WordPress sites with `caching.enable` ([[016]]) run an nginx FastCGI page cache, but nothing tells the operator how well it works. Collect **per-site cache metrics** and show them in the web UI, next to the other per-site metrics (quality analysis [[026]], change history [[031]]) and in the global dashboard ([[019]], [[020]]).

## Initial proposal (to review)

Metrics per WordPress site with caching:
- Responses by cache status (`$upstream_cache_status`: HIT, MISS, BYPASS, EXPIRED, STALE, UPDATING, REVALIDATED) and hit ratio, over time windows (last hour, day, week).
- Why requests bypass the cache (the `$skip_cache` rule that matched: POST, query string, wp-admin/feeds/sitemaps, logged-in cookies), to tune the rules.
- Cache size on disk (`/var/cache/nginx/<appName>`) against `max_size`, and number of entries.
- Purges: count and time of the last `/purge` and `/purgeall`.

Collection, following ADR 0001 (own JSON first, optional Prometheus exporter later):
- A dedicated nginx access log per cached site with a minimal `log_format` (time, cache status, bypass reason, response time; no client IPs), so the existing access logs and `accessLogFormat` stay untouched.
- A timer (or the site helper, [[017]]) aggregates it into JSON under `stateDir`, which the CLI (`muelle metrics <site>`?) and the UI read.
- Disk usage and entry count from the cache directory.

## Open decisions

- Log-based aggregation vs an nginx module with per-zone cache stats (e.g. VTS): the module is more precise but adds a dependency (ADR 0001).
- Aggregation granularity and retention.
- Whether this grows into a generic per-site traffic metrics feature (requests, status codes, latency) for every kind, with cache metrics as the WordPress-specific part.
- Alert thresholds (low hit ratio, cache near `max_size`) for [[029]].

## When starting this issue

- [ ] Refresh this issue's context with what the blocking issues actually resolved and implemented.
- [ ] Review ADR 0001 (decoupling): does this phase couple something new, or is it time to decouple something?
- [ ] Review `docs/src/explanation/host-contract.md` and update it with any new host assumption.
- [ ] Resolve the open decisions above (or record why they are deferred) before implementing.
