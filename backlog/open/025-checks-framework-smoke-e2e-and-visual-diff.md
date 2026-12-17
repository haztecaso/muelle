+++
title = "Checks framework: smoke, e2e and visual diff"
type = "idea"
origin = "manual"
created = 2026-12-10
labels = [
    "roadmap",
]
github = 61
+++

## Context and goal

A **kind-agnostic checks framework**: smoke HTTP checks, e2e tests (Playwright) and visual diffs, runnable against any URL (prod, preview, staging). Reused by quality analysis, the change history and automatic updates.

Blocked by [[015]] (done).

## Initial proposal (to review)

**Where definitions live** (in the operator's config; muelle defines the format):
- Declarative smoke checks in Nix, per site: `checks.urls = [ { path = "/"; status = 200; contains = "..."; } ]`, `maxResponseMs`.
- E2E specs are code: `checks.e2e.src` (a path or flake input), copied to the store and deployed with the system.
- Visual baselines are **data, not code**: stored in muelle's state (`<stateDir>/baselines/<site>/`), accepted or rejected from the CLI/UI (Percy/Chromatic style).
- Masks for dynamic regions and per-page thresholds in the Nix definition.

**When the site changes on purpose:** broken e2e runs are marked "expected change" and the spec is fixed in the operator's repo; visual diffs get an "accept as new baseline" action.

**Triggers:** automatic update; periodic (daily); manual (CLI/UI); **change detection** from a cheap inventory fingerprint (plugin/theme versions, latest `post_modified`, active theme hash) compared by a timer → a `change` run. A WordPress hook calling muelle on save would be real-time but couples WordPress to muelle and needs network: later.

**Policy by run context:**
- `update`: strict, near-zero visual diff, any failure triggers rollback.
- `change`: informational, stores the diff in the history and proposes a new baseline.
- `scheduled`: compares against the accepted baseline, alerts above threshold.
- `manual`: informational.

Runs on an executor when available (browsers are heavy).

## Open decisions

- Playwright packaging (`playwright-driver.browsers` from nixpkgs), test runner language.
- Where specs live for each operator (in their system config or a separate private repo).
- Baseline storage format and retention; screenshot viewports.

## When starting this issue

- [ ] Refresh this issue's context with what the blocking issues actually resolved and implemented.
- [ ] Review ADR 0001 (decoupling): does this phase couple something new, or is it time to decouple something?
- [ ] Review `docs/src/explanation/host-contract.md` and update it with any new host assumption.
- [ ] Resolve the open decisions above (or record why they are deferred) before implementing.

## Comments

### 2026-12-12T14:36:29Z

Requirement from [[042]] / PR #93 for the checks framework: a post-deploy **outcome check** for WordPress sites, as an anonymous visitor: `GET /wp-json/wp/v2/users`, `GET /?rest_route=/wp/v2/users` and `GET /?author=1` must not return 200 or a redirect to `/author/<login>/` while `hardening.restUsers` is on. It must also run against the page cache (the plain `/wp-json/wp/v2/users` URL is cacheable and kept answering 200 after the plugin was installed, until the cache was emptied). Checking the effect, not the presence of the plugin file, is what catches a theme or plugin reopening the endpoint.
