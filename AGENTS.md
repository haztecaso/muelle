# Agent instructions

Guidance for coding agents working on muelle. Commands, layout and CI are in
[`docs/src/development.md`](docs/src/development.md); read it first. This file
only holds what the code does not tell you.

## Scope and boundaries

- muelle is **public and generic**. Never put an operator's specifics in code,
  docs, tests, commits, PRs or issues: host names, IP addresses, networks or
  VPNs, domains, site lists, users, backup destinations. Tests use `*.test`
  names.
- Dependency goes one way: an operator's NixOS configuration depends on
  muelle, never the reverse. muelle must not assume a specific identity
  provider, network layout or host topology; it takes them as options.
- Every assumption muelle makes about the host (auth gate, headers set by a
  proxy, ACME certs, DNS, services managed by NixOS) is written down in
  `docs/src/explanation/host-contract.md`. A change that adds one updates
  that page.
- Technology coupling is tracked in ADR 0001
  (`docs/src/explanation/decisions/0001-decoupling.md`): ports and adapters,
  one adapter until a second is needed. Check it when a change touches
  GitHub, borg, a web stack or the host topology.

## Conventions

- Everything in English.
- The Python package has **no runtime dependencies** (stdlib only).
- Before calling work done, run the checks in `development.md`: pytest, ruff,
  ty, nixfmt and `nix flake check` (module eval tests, config parity, docs
  and the NixOS VM test).
- Changes land through pull requests to `main`. Never push to `main`, and
  never create tags or releases without the maintainer's explicit approval.
- Breaking option changes get no alias; use `lib.mkRemovedOptionModule` (or
  `mkRenamedOptionModule` only when asked) with a message pointing to the new
  option, and add an entry to `docs/src/guides/upgrading.md`.

## Versioning

- Semver for the whole repo, with two public interfaces: the NixOS module
  options and the action/payload. A major release when either breaks. The
  payload's `protocol` is the compatibility signal between action and host.
- Deprecate first, remove later: new behaviour ships in a minor next to the
  old one, the old one warns as deprecated, and removals are batched into the
  next major. Do not hold features back to batch them.
- Experimental surfaces (documented as such) may change in minors.
- Release notes have **Host** and **CI action** sections; say so explicitly
  when the action is unchanged.
- Before tagging `vX.Y.Z`, bump `version` in `pyproject.toml` in a commit of
  the release PR (or a PR of its own, merged before the tag). The package, its
  store path and every diff of a host's closure take their version from there.
  `release.yml` fails when it differs from the tag (it stayed at 3.2.0 through
  v4.2.1, before that check).

## Roadmap and issues

- The roadmap is the epic #68: phases as sub-issues with native "blocked by"
  relations.
- Phase issues carry a proposal, not decisions. When starting one, go through
  its "When starting this issue" checklist: refresh its context with what the
  blocking issues actually implemented, and resolve the open decisions **with
  the maintainer** before implementing.
- If the implementation departs from the issue, say so in the PR and update
  the issue text.
