+++
title = "Web UI redesign: UI/UX analysis"
type = "idea"
origin = "manual"
created = 2026-12-10
labels = ["roadmap"]
github = 55
+++

## Context and goal

The web UI is going to be **redesigned from scratch**: UI/UX, stack, architecture and code design. The current listing design is ignored. This issue is the initial UI/UX analysis, done by hand: information architecture first (screen inventory, greyscale structures), real product references chosen by the maintainer, tokens in a design document, then one screen at a time with a screenshot review loop. Agentic design skills (*taste*, *impeccable*) were tried and dropped: their output was generic.

No blockers: can start any time.

## Initial proposal (to review)

Scope of the analysis:
- Information architecture: global dashboard (summary metrics across all sites), per-site detail page, kind-specific views (static, WordPress, future apps), backups and history, jobs and logs.
- Key flows: deploy status, backup preview → restore confirmation, update runs and their checks, accepting a new visual baseline, alerts.
- Destructive-action UX: double confirmation, clear environment labels (prod vs preview), audit trail.
- Output: wireframes/mockups and a short design system, as input to the UI architecture issue.

## Open decisions

- How to capture the design output (inventory, tokens, screens) in the repo, and when to delete the throwaway prototypes.
- Desktop-first or mobile-friendly from the start?

## When starting this issue

- [ ] Refresh this issue's context with what the blocking issues actually resolved and implemented.
- [ ] Review ADR 0001 (decoupling): does this phase couple something new, or is it time to decouple something?
- [ ] Review `docs/src/explanation/host-contract.md` and update it with any new host assumption.
- [ ] Resolve the open decisions above (or record why they are deferred) before implementing.

## Comments

### 2026-12-10T15:35:06Z

Metrics idea for the dashboard and the per-site WordPress view: FastCGI cache metrics (hit ratio by status, bypass reasons, cache size, purges), proposed in [[034]].
