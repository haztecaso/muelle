+++
title = "Quality analysis: links, Lighthouse, page weight, disk usage"
type = "idea"
origin = "manual"
created = 2026-12-10
labels = [
    "roadmap",
]
github = 62
+++

## Context and goal

**Quality analysis** per site: broken links, Lighthouse scores, page weight as seen by the client, and disk usage on the server. Scheduled, stored with history, shown in the UI.

Blocked by [[025]].

## Initial proposal (to review)

- Link checking with lychee (already used in muelle's own CI).
- Lighthouse (or an equivalent) headless, on an executor when available.
- Page weight from the client side (transfer size, requests); server side `du` of releases/roots and database size (from the inventory).
- Stored as JSON per run; trends in the UI. Optional: read existing uptime probes (e.g. a Prometheus blackbox exporter) instead of duplicating them.

## Open decisions

- Tooling for Lighthouse in Nix; frequency and pages to analyse.
- Thresholds that trigger alerts.

## When starting this issue

- [ ] Refresh this issue's context with what the blocking issues actually resolved and implemented.
- [ ] Review ADR 0001 (decoupling): does this phase couple something new, or is it time to decouple something?
- [ ] Review `docs/src/explanation/host-contract.md` and update it with any new host assumption.
- [ ] Resolve the open decisions above (or record why they are deferred) before implementing.
