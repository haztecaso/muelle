+++
title = "Alerts: email and Telegram"
type = "idea"
origin = "manual"
created = 2026-12-10
labels = [
    "roadmap",
]
github = 65
+++

## Context and goal

**Alerts** for serious events, by email and Telegram (and possibly a generic webhook). muelle has no notifications today; the only feedback is the GitHub Deployment state reported to CI. Independent phase.

Blocked by [[015]] (done).

## Initial proposal (to review)

- Event sources: failed deploys, stale or failed backups, failed updates and rollbacks, broken checks, orphaned previews, integrity signals (checksums, new admins).
- Channels as adapters: SMTP, Telegram bot, generic webhook. Secrets via files (`LoadCredential`).
- Rate limiting and deduplication (one alert per incident, recovery message).

## Open decisions

- Use an existing tool (apprise) or a minimal built-in implementation.
- Severity levels and routing per channel.

## When starting this issue

- [ ] Refresh this issue's context with what the blocking issues actually resolved and implemented.
- [ ] Review ADR 0001 (decoupling): does this phase couple something new, or is it time to decouple something?
- [ ] Review `docs/src/explanation/host-contract.md` and update it with any new host assumption.
- [ ] Resolve the open decisions above (or record why they are deferred) before implementing.
