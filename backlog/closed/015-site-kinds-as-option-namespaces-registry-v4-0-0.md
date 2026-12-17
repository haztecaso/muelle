+++
title = "Site kinds as option namespaces + registry (v4.0.0)"
type = "idea"
origin = "manual"
created = 2026-12-10
labels = [
    "roadmap",
]
github = 51
prs = [
    70,
]
closed = "implemented"
closed_at = 2026-12-10
+++

## Context and goal

Every muelle site is static today, declared in `services.muelle.sites.<name>`. To add other kinds (WordPress first, apps later) each kind gets **its own option namespace**, with shared core submodules and an internal registry that core, the CLI and the UI read. Status: **decided**, part of phase 1. **Breaking change, no alias: v4.0.0.**

Why namespaces rather than a `kind` enum: a NixOS submodule cannot hide options by value, so with an enum every site would carry every kind's options, required options of one kind would become nullable and validated by assertions, and each new kind makes it worse. `types.attrTag` gives correct types but a closed set of variants defined in core. Namespaces keep each `nix/modules/<kind>/` self-contained, as [[013]] intended.

## Design

```nix
services.muelle = {
  static.sites.<name> = { repo = ...; domain = ...; ... };
  # wordpress.sites.<name> in the WordPress kind issue
};
```

- `nix/modules/core/site-common.nix`: name validation (current regex), `domain`, `acmeHost`, `headers`, log paths.
- `nix/modules/core/ci.nix`: `repo`, `secretFile`, `envs`, `prodBranches`, `prodUrl`, `previewTtlDays`, `publicApex`; imported only by kinds deployed from CI.
- `nix/modules/core/registry.nix`: internal read-only `services.muelle.registry.<name>` (`kind`, `domain`, `prodUrl`, `capabilities`, UI data) plus an assertion that names are unique across kinds.
- Webhook hooks, `LoadCredential` and per-site tmpfiles iterate over registry entries with the `deploy` capability.
- `previewVhost` is renamed `gateVhost` (it gates the listing too).
- Config JSON gains `kind` per site (`core/settings.nix`, `config.py`, `checks.config-parity`).

## Docs

- `docs/src/guides/upgrading.md`: v4 section (rename table).
- New `docs/src/explanation/host-contract.md`: what muelle assumes from the host. The gate module protects `location /` only and leaves `/hooks/` and `/status/` open; an ACME cert for `domain` and `*.<domain>` plus wildcard DNS; nginx (and later MariaDB) managed by NixOS. Every later phase that adds an assumption updates this page.
- New `docs/src/explanation/decisions/0001-decoupling.md` (ADR): ports and adapters with one adapter until a second is needed. Status: GitHub and borg stay coupled; stacks coupled for now, components planned (stack-components issue); identity via standards; topology via generic executors; nginx, systemd and NixOS accepted as base coupling.

## Verification

`uv run pytest`; `nix flake check -L` (eval: registry, duplicate names, renamed options; config-parity; VM test with `static.sites`).


## Implementation notes (from a first read of the code)

- **Registry carries the CI options.** Each registry entry can hold the site's CI attrs (`repo`, `secretFile`, `envs`, `prodBranches`, `prodUrl`, `publicApex`, `previewTtlDays`), or null for kinds not deployed from CI. Then `core/units.nix` (hooks, `LoadCredential`), the per-site tmpfiles in `core/default.nix` and `core/settings.nix` read only the registry and stop depending on `static/`.
- **`site-common.nix` may not pay off yet.** `domain` is optional for static sites and required for WordPress, so the only clearly shared piece is name validation, which fits in the registry assertion. Skip the file if it ends up empty; record why in the PR.
- **Python:** it only handles deployable sites, so adding `kind` to `config.Site` (and to `checks.config-parity`) is enough for this issue.
- **Breaking change, helpful errors:** `lib.mkRemovedOptionModule` for `services.muelle.sites` and `services.muelle.previewVhost`, with a message pointing to `static.sites` / `gateVhost`. No aliases.
- **Only the global option is renamed:** per-site `previewVhost` really is the site's preview vhost and keeps its name; the global one becomes `gateVhost` because it also gates the listing.
- Update every reference: `tests/eval.nix`, `tests/vm.nix`, `tests/config-parity.nix`, README, `docs/src/getting-started/host-setup.md`, `docs/src/guides/previews.md`, `docs/src/explanation/architecture.md`, `nix/docs.nix`.

## ADR 0001 raw material

Ports and adapters, one adapter until a second is needed. What is cheap now is getting names and module boundaries right, not abstract interfaces.

| Technology | Boundary (port) | Status | Cost of doing it now |
|---|---|---|---|
| GitHub | `ArtifactSource` + CI identity (payload, `artifactUrlBase`), composite action | **stays coupled** | low: already mostly isolated in `download.py`/`client.py`; Forgejo would be the second adapter |
| Identity provider | trusted forward-auth headers / OIDC (standards) | none in muelle | zero |
| borg | `BackupStore`: create, list, info, mount, extract, prune | **stays coupled** | medium: shape the backups module this way from the start |
| Stacks (php+mysql, node+postgres) | components composing a kind: `webserver`, `runtime`, `database`, `files`, each with backup/restore/ephemeral-environment steps | **coupled for now, planned** ([[030]]) | low if WordPress code keeps mysql/php logic separable |
| Topology | `executors.<name>` with generic address and transport | requirement: muelle never knows host names or networks | zero |
| Notifications | channel adapters (SMTP, Telegram, webhook) | — | — |
| Metrics | own JSON + optional Prometheus exporter | — | — |
| nginx, systemd, NixOS | accepted base coupling | — | — |

## Process

- Phase 1 = this issue, [[016]] and [[017]], on branches `feat/kinds` → `feat/wordpress-kind` → `feat/site-helper`, one PR each.
- **One v4.0.0 release once [[015]] and [[016]] are merged** (operators migrate once); [[017]] can follow as v4.1.0.


## Versioning (part of this issue)

- [ ] Fix the documented policy in `docs/src/guides/versioning.md` and `docs/src/explanation/protocol.md`: **semver for the whole repo, with two public interfaces**, the NixOS module options and the action/protocol. A major release happens when either breaks (practice since v2.2.0/v3.0.0 already broke host options, contradicting the current text). The payload's `protocol` stays the compatibility signal between action and host, independent of the package version.
- [ ] Release notes get two sections, **Host** and **CI action**; when the action is unchanged they say so ("CI: no changes, the Dependabot bump is safe").
- [ ] Remove the deprecated `securityHeaders` (global and per site, deprecated since 3.2.0) in v4.0.0, so it does not force another major later.
- [ ] `upgrading.md`: v3 → v4 section covering the renames, the removed `securityHeaders` and the experimental status of the WordPress kind ([[016]]).


## Documentation updates (part of this issue)

- [ ] `docs/src/development.md`: module layout becomes `core/` (with the registry) + one directory per kind; "CI and releases" gets the new versioning policy (Host / CI action release notes, deprecate then remove in the next major); rule that a change adding a host assumption updates `host-contract.md`.
- [ ] `docs/src/SUMMARY.md`: entries for `explanation/host-contract.md` and an ADR index (`explanation/decisions/`).
- [ ] `README.md`: host example with `static.sites` and `gateVhost`; WordPress out of "Not yet" once [[016]] lands.
- [ ] `AGENTS.md` (PR #69): drop the "(added in [[015]])" notes once `host-contract.md` and ADR 0001 exist.

## Comments

### 2026-12-10T14:23:13Z

Implemented in PR #70. Departures from the text above:

1. **No `core/site-common.nix`.** The only piece clearly shared across kinds is name validation, which lives in the registry assertions; `domain` is optional for static and will be required for WordPress. Shared pieces can be extracted in [[016]] when there is a second user.
2. **`prodUrl` sits at the top of the registry entry, not inside `ci`.** Every kind has a public prod URL, deployed from CI or not.
3. **The registry is two internal options**: `services.muelle.registryEntries` (a list each kind appends to) and `services.muelle.registry` (read-only, by name). With an `attrsOf` written by every kind, a duplicate name would merge both definitions and fail with "conflicting definition values" instead of the assertion naming both sites. [[016]] registers WordPress sites through `registryEntries`.
4. **No UI data in registry entries yet**; it lands with the UI ([[020]]).
5. **Prod-domain uniqueness moved from `static/` to the registry**, so it now holds across kinds.
6. **The experimental status of the WordPress kind** in `upgrading.md` is left to [[016]], which introduces it.

Also done here, from the updated checklists: versioning policy in `versioning.md`, `protocol.md` and `development.md`; Host / CI action sections in the release notes (`release.yml`); `securityHeaders` removed; ADR index page; `AGENTS.md` notes dropped.
