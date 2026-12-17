+++
title = "Restructure the NixOS module for growth and maintainability"
type = "task"
origin = "manual"
created = 2026-11-04
labels = [
    "enhancement",
]
github = 31
prs = [
    33,
]
closed = "implemented"
closed_at = 2026-11-04
+++

`module.nix` is a single 490-line file mixing option declarations, the Python config JSON, webhook hook definitions, systemd units and four kinds of nginx vhosts. It works, but every upcoming change lands in the same file: new features on static sites ([[003]] rollback/promote, [[004]] admin CLI, [[005]] branch policy, [[010]] security headers) and, later, new site kinds (Node/JVM apps, WordPress, per the README's "Not yet"). Restructure it for readability and so those changes have an obvious place to go.

## Current state

- **One file, all concerns**: options, `configFile`, `hook`, `previewVhosts` / `prodVhosts` / `redirectVhosts`, the index vhost, systemd units, tmpfiles, assertions.
- **Untyped vhost options**: `previewVhost`, `previewVhostDefaults` and `indexVhost` are `types.attrs`. No type checking, no documentation of the accepted attributes, and no deep merge: a second definition replaces the first instead of merging (e.g. `indexVhost.locations."/"` set in two modules).
- **Duplicated systemd hardening** between `webhook` and `muelle-prune`.
- **Hand-kept Nix↔Python mapping**: `configFile` keys must match `muelle.config.Config` ("keys match the fields of ..."), and nothing checks that they do.
- **Only a VM test**: assertions, the generated JSON and the vhost shapes are only exercised by the full NixOS VM test, which is slow and doesn't cover failure paths (e.g. assertions that must fire).

## Proposal

### Layout

Split by concern, keeping static serving self-contained so a second site kind would be a sibling rather than more branches in shared code. Roughly:

```
nix/modules/
  default.nix      # imports, top-level options shared by every kind
  options.nix      # or per-area options next to their config
  core/            # user, dirs, webhook daemon, hooks, prune timer, config JSON, hardening
  nginx/           # muelle domain vhost (hooks, status, listing)
  static/          # site submodule, prod/preview/redirect vhosts
```

No `kind` option yet: it gets added when a second kind is actually implemented, so we don't guess the abstraction. The point now is only that "static" is a unit with clear inputs (site table, paths) and outputs (vhosts, config entries).

Exact file boundaries are to be decided in the PR. The guiding rule: a reader looking for "how is the prod vhost built" or "what does the webhook unit run as" opens one small file.

### Typed vhost options

Replace the `types.attrs` options with nginx's own vhost submodule type (e.g. derived from `options.services.nginx.virtualHosts.type.nestedTypes.elemType`, or a `types.deferredModule` merged into the vhost), so definitions are type-checked, deep-merged with muelle's defaults, and documented in the options reference.

Check: how `previewVhostDefaults` → per-site `previewVhost` defaulting behaves with a submodule type (defaults vs user definitions, `mkDefault` priorities).

### Eval tests

Cheap `nix flake check` checks that evaluate the module without booting a VM:

- assertions fire on bad input (empty sites, invalid names, duplicate domains);
- generated config JSON for a sample config (snapshot or targeted asserts);
- vhost shapes (server names, roots, merged user attributes);
- **Nix↔Python parity**: the keys of the generated config match `muelle.config.Config` fields (checked from either side).

### Other cleanups

- One shared hardening attrset for every muelle unit.
- Readability pass: names, comments where behaviour is non-obvious, consistent `lib.` usage.

## Compatibility

Breaking option changes are fine (prototype status), with no `mkRenamedOptionModule` shims; call them out in the release notes. The existing `previewDomain` removal shim can go too.

## Research

Compare with how comparable out-of-tree modules are organised (e.g. srvos, simple-nixos-mailserver, nixpkgs modules with several submodules such as `services.nginx` itself) and the nixpkgs module conventions (RFC 42 `settings` where it fits, `literalExpression` for computed defaults, `mkPackageOption`). Record which conventions we adopt in the PR.

## Not in scope

- New site kinds or a `kind` option.
- A `package` option / overlay.
- Splitting the VM test.
- flake-parts.

## Done when

- The module is split per the layout; the VM test passes unchanged in behaviour.
- Vhost options are typed and deep-merge.
- Eval tests run in `nix flake check`, including the config parity check.

## Comments

### 2026-11-04T22:30:39Z

Notes from [[010]], [[005]], [[004]] (PRs #27, #28, #29) and PR #32, for whoever picks this up:

- **New pieces in `module.nix`** that need a home in the split:
  - `cli`: the `muelle` admin wrapper (sets `MUELLE_CONFIG`, re-runs itself as `muelle` via `runuser`/`sudo`), installed with `lib.hiPrio` in `environment.systemPackages`. It belongs in `core/` next to the webhook unit and the config JSON.
  - `securityHeaders` (global + per site) and `listingHeaders` (CSP and `Referrer-Policy` for the listing and `/status/`). The global option goes with the shared nginx parts, the per-site one with `static/`.
  - `prodBranches` (site option, feeds `prod_branches` in the config JSON).
  - tmpfiles now also create `<stateDir>/jobs` (PR #32).
- **Hardening duplication** is now real in two units: `webhook` and `muelle-prune`, both running the same package and config. A shared `hardening` attrset (or a small helper making a muelle oneshot unit) would cover both, and any future host-side unit (e.g. a promote/rollback runner for [[003]]).
- **Nix↔Python config mapping**: `prod_branches` is nullable (`null` = any branch), which `Config.from_json` has to keep as `None`. That's an example of what an eval test comparing the generated JSON to `Config` fields would catch.
- **Typed vhost options**: be careful with `extraConfig` merging. muelle now appends `securityHeaders` to the prod, preview and redirect vhosts' `extraConfig`, and nginx drops server-level `add_header` in any location that sets its own, so user-supplied locations with `add_header` lose them. That's documented in the option description, but a typed submodule could make it easier to see.
- **Eval test candidates** from these PRs: `prodBranches = null` vs a list in the generated JSON, `securityHeaders = ""` removes the headers from every vhost, the CLI wrapper is in `systemPackages`.
