+++
title = "More wp-cli integrations"
type = "idea"
origin = "manual"
created = 2026-12-10
labels = [
    "roadmap",
]
github = 63
+++

## Context and goal

More **wp-cli integrations** through the site helper, as new whitelisted actions and inventory fields.

Blocked by [[017]] (done).

## Initial proposal (to review)

- Daily `wp core verify-checksums` and `wp plugin verify-checksums --all` as integrity/malware signals.
- Admin audit: `wp user list --role=administrator` (new admins → alert).
- Stuck cron events (`wp cron event list`).
- Maintenance: `wp transient delete --expired`, `wp db optimize`.
- `wp search-replace` for domain migrations (with a backup first).
- PHP version per pool, WordPress/PHP compatibility warnings.

## Open decisions

- Which actions are read-only (inventory) vs write actions needing confirmation.
- Which signals raise alerts.

## When starting this issue

- [ ] Refresh this issue's context with what the blocking issues actually resolved and implemented.
- [ ] Review ADR 0001 (decoupling): does this phase couple something new, or is it time to decouple something?
- [ ] Review `docs/src/explanation/host-contract.md` and update it with any new host assumption.
- [ ] Resolve the open decisions above (or record why they are deferred) before implementing.
