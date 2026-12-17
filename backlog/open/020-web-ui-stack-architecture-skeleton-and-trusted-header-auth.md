+++
title = "Web UI: stack, architecture, skeleton and trusted-header auth"
type = "idea"
origin = "manual"
created = 2026-12-10
labels = [
    "roadmap",
]
github = 56
+++

## Context and goal

Replace the static listing with a **server-side web UI**: new stack, architecture and skeleton, authentication via trusted forward-auth headers, and the first views (static sites: slots, releases, jobs). Every later feature adds its own views as a sub-task; no feature is blocked on the UI (CLI + JSON first).

Blocked by [[015]] (done) and [[019]].

## Initial proposal (to review)

- Server process on the main host, listening **only on a unix socket readable by nginx**, never on TCP, so it is reachable only through the reverse proxy.
- Identity from the proxy (authelia, authentik, oauth2-proxy... all set these):
  ```nix
  services.muelle.ui.auth = {
    mode = "trusted-header";   # | "none" for dev/tests; "oidc" if ever needed
    userHeader = "Remote-User";
    groupsHeader = "Remote-Groups";
    adminGroups = [ ... ];      # v1: one group with full access
  };
  ```
  The proxy must overwrite those headers (documented in `host-contract.md`).
- Authorization v1: a single admin group with full access. Per-site or per-role permissions (admin, viewer) are a possible later issue.
- Write actions: CSRF protection (token + Origin check), audit log with the user, double confirmation for destructive actions; actions are queued as jobs for the existing worker.
- `/hooks/` and `/status/` keep working for CI.

## Open decisions

- Stack: Python stdlib server vs a small framework (breaks the "no runtime dependencies" rule?), server-rendered HTML + htmx vs SPA.
- Keep generating `index.json`/static HTML as a fallback?
- Static site rollback/promote ([[003]]) as the first write action here?

## When starting this issue

- [ ] Refresh this issue's context with what the blocking issues actually resolved and implemented.
- [ ] Review ADR 0001 (decoupling): does this phase couple something new, or is it time to decouple something?
- [ ] Review `docs/src/explanation/host-contract.md` and update it with any new host assumption.
- [ ] Resolve the open decisions above (or record why they are deferred) before implementing.


## Release impact

Probably breaks host options or files. Per the versioning policy in [[032]]: ship the new behaviour in a v4.x minor alongside the old one, deprecate the old one with a warning, and remove it in v5.

## Comments

### 2026-12-10T14:29:51Z

Note from [[015]] (merged in PR #70): registry entries (`services.muelle.registry.<name>`) carry `kind`, `domain`, `prodUrl`, `capabilities` and `ci`, but no UI data yet. Anything the UI needs per site (display name, grouping, links) is added to the entry in `nix/modules/core/registry.nix` as part of this issue.

### 2026-12-10T15:58:47Z

From [[017]]: whether to adopt **pydantic** (and runtime dependencies in general) is deferred to this issue, to be decided together with the web stack.

Context to keep in mind:

- The CI action runs the client with `PYTHONPATH=$GITHUB_ACTION_PATH/src python -m muelle.client`, without installing anything. Whatever is adopted, `muelle.client` and `muelle.protocol` must stay stdlib-only, so this likely means splitting the package into a stdlib client and a host side with dependencies.
- AGENTS.md says the package has no runtime dependencies; adopting any changes that rule (once).
- [[017]] models the config JSON with frozen dataclasses: an abstract `Site` with a `kind` discriminator and optional capability components (`deploy`, `helper`), one subclass per kind. They map almost 1:1 to pydantic (`Annotated[StaticSite | WordPressSite, Field(discriminator="kind")]`), so migrating is mechanical. [[017]] adds only minimal stdlib validation (unknown kind, missing/extra keys, strict helper requests).
