+++
title = "Roadmap: web platform manager (kinds, WordPress, backups, previews, updates, checks)"
type = "epic"
origin = "manual"
created = 2026-12-10
labels = [
    "roadmap",
]
github = 68
+++

## Goal

Grow muelle from a static-site deploy receiver into a self-hosted **web platform manager** for NixOS hosts: one place to deploy, inspect, back up, preview, restore, update and check every site on a host, whatever its kind (static, WordPress, later Node/JVM apps).

muelle stays a public, generic library. Everything specific to one operator (host names, networks, identity provider, backup destinations, site lists, e2e specs) lives in the operator's own configuration and reaches muelle only through options.

## Principles

- **Mechanism in muelle, data in the operator's config.** muelle never assumes host names, network layout (VPNs, private addresses) or a specific identity provider.
- **One-way dependency.** The operator's config depends on muelle, never the reverse. Assumptions muelle makes about the host are written down in `docs/src/explanation/host-contract.md` (added in the kinds issue) and kept current by every phase.
- **CLI + JSON first, UI consumes.** No feature is blocked on the web UI; UI views are sub-tasks of each feature issue.
- **Ports and adapters, one adapter until a second is needed.** Recorded in ADR 0001 (`docs/src/explanation/decisions/0001-decoupling.md`). Current status:
  - GitHub (artifact source, CI identity): stays coupled.
  - borg (backup store): stays coupled, but behind a narrow `BackupStore`-shaped module boundary.
  - Stacks (php+mysql, node+postgres): coupled for now; decoupling into components is a near-term goal (see the stack-components issue).
  - Identity: standards only (trusted forward-auth headers; OIDC if ever needed).
  - Topology: generic executors (address + transport), never host names.
- **Decisions are taken when an issue is started.** Each phase issue carries an initial proposal, a list of open decisions and a "when starting this issue" checklist. Proposals are not decisions.

## Phases and dependencies

Dependencies are tracked as native "blocked by" relations. Critical paths: kinds → wordpress kind → site helper → restore → updates, and backups/executors → ephemeral environments → updates.

| Issue | Blocked by (open issues only) |
|---|---|
| [[015]] Site kinds as namespaces + registry (v4.0.0) (**done**) | — |
| [[016]] WordPress kind (**done**) | — |
| [[017]] Socket-activated site helper + on-demand WordPress inventory (**done**) | — |
| [[018]] Automatic WordPress init on activation | — |
| [[019]] UI/UX analysis | — |
| [[020]] Web UI: stack, architecture, skeleton, trusted-header auth | [[019]] |
| [[021]] Per-site backups + backup inventory (**done**: PR #77, PR #84; restore validation moves to [[023]]) | — |
| [[022]] Remote executors | — |
| [[023]] Ephemeral environments from backups (backup previews) | [[022]] |
| [[024]] Definitive restore | — |
| [[025]] Checks framework (smoke, e2e, visual diff) | — |
| [[026]] Quality analysis (links, Lighthouse, weight, disk) | [[025]] |
| [[039]] Security and privacy checks (vulnerabilities, leaks, exposure) | [[025]] |
| [[027]] More wp-cli integrations | — |
| [[028]] WordPress updates with staging and automatic rollback | [[023]], [[024]], [[025]] |
| [[029]] Alerts (email, Telegram) | — |
| [[030]] Stack components (decouple php/mysql/node/postgres) | — |
| [[031]] Change history per backup | [[025]] |
| [[035]] Retire coarse whole-host backups | [[023]] (a tested restore), plus a validation period |
| [[040]] Periodic `borg check` of the backup repositories | — |
| [[003]] Rollback and promote (static) | — |



## Working across muelle and an operator's configuration

Many phases have a counterpart in the operator's own (private) configuration. They proceed in parallel:

1. **muelle, on a branch:** implement the phase with its tests (`pytest`, `nix flake check`, VM test). Nothing is released.
2. **Operator config, on a branch in parallel:** adapt the configuration against the local muelle branch with `--override-input muelle path:<checkout>`, so the real integration is validated before any release.
3. **Cross-check gates the muelle PR:** e.g. for the WordPress kind, build the operator's system before and after and diff the generated nginx config, php-fpm units and MariaDB setup. Anything wrong is fixed in muelle, not patched in the operator's config.
4. **Merge the muelle PR, then release** (with the maintainer's approval). Phase 1 ships as a single v4.0.0 once [[015]] and [[016]] are merged.
5. **Operator config:** drop the override, update the `muelle` flake input, open its PR.
6. **Deploy** (manual rebuild by the operator) and check in production.

Rules:
- An operator-side task can start as soon as its muelle counterpart exists on a branch; it only closes after the release.
- Generic changes belong to muelle issues, host-specific ones to the operator's. If the operator's config needs an option muelle lacks, that is a muelle change, not a local workaround.


## Versioning and releases

- **Semver for the whole repo**, with two public interfaces: NixOS module options and action/protocol. A major release when either breaks; `protocol` in the payload remains the action/host compatibility signal. Release notes have **Host** and **CI action** sections (policy fixed in [[015]]).
- **Deprecate, then batch removals.** New things ship in minor releases next to the old ones, the old ones warn as deprecated (as `securityHeaders` did), and removals are grouped into the next major. Features are never held back just to batch them.
- **Experimental surfaces** (WordPress kind in v4, the new UI when it lands) may change in minors until declared stable, documented in `upgrading.md`.
- **No release candidates needed:** integration is validated before release with `--override-input` (see "Working across muelle and an operator's configuration").
- Expected majors:
  - **v4.0.0**: kinds and registry ([[015]]) + WordPress kind ([[016]]) + removal of `securityHeaders`.
  - **v5**: cleanup after the new UI ([[020]]: static listing, `indexVhost`, `muelle index`, `index.json`), stack components ([[030]]: WordPress option shape) and muelle-managed backups ([[021]], [[035]]: the kind's `mysqlBackup` integration), all deprecated first in v4.x minors.
  - **OIDC ([[002]])** changes protocol and action inputs, the only one affecting site repos; ideally released together with v5.
  - Likely additive: [[003]], [[014]], [[017]] and most other phases.
