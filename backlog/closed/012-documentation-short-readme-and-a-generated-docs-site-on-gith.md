+++
title = "Documentation: short README and a generated docs site on GitHub Pages"
type = "task"
origin = "manual"
created = 2026-11-04
labels = [
    "documentation",
]
github = 30
prs = [
    37,
]
closed = "implemented"
closed_at = 2026-11-04
+++

The README has grown into the full manual (architecture, security model, host setup, migration, action usage, versioning, payload, development). Split it: a short README for first contact, and a documentation site on GitHub Pages built from markdown, with every reference page generated from its source of truth.

## Scope

### README (pitch + quickstart)

- What muelle is and why (pull-based, CI never gets shell access, Nix is the only authority on sites/envs/paths), the flow diagram.
- Minimal host config and minimal workflow.
- Status, links to the docs site.

Everything else moves to the site. The README is also what the GitHub Marketplace shows for the action, so the quickstart must stand on its own.

### Docs site

Stack: **mdBook**, hand-written pages in `docs/`, built by `nix build .#docs` (hermetic, same tool locally and in CI). Chosen over MkDocs Material (used by srvos, nixos-anywhere, devenv; Material is now in maintenance mode) and ndg (Nix-options focused, younger). mdBook is what flake.parts, crane and attic use.

Possible structure (Diátaxis-ish):

- Getting started: host setup, first workflow, first deploy.
- Guides: migrating an existing site, gating previews (auth, cookies, see [[010]]), redirects, environments, versioning and pinning the action.
- Explanation: architecture, security model, protocol versioning.
- Reference (generated, see below): NixOS options, action inputs/outputs, payload and status API, Python modules.
- Development: dev shell, tests, CI, release process.

### Generated reference

Nothing in the reference is written by hand twice:

- **NixOS options**: `pkgs.nixosOptionsDoc` over the module, rendered as commonmark into the book. Option descriptions are already markdown, so this works with the current module. It picks up the refactor's option tree whenever that lands.
- **Action inputs/outputs**: generated from `action.yml` (descriptions, defaults, required).
- **Python**: generated from the docstrings of `src/muelle`. Mostly developer-facing (receiver, worker, client internals), plus the `muelle-client` env-var interface.

Cross-links between the three where possible (e.g. an option's page mentioning the config field it maps to, the action input mapping to the payload field).

### CI

- PRs: build the docs (`nix build .#docs`) and check links (e.g. lychee), as part of `ci` or a separate required check.
- `main`: deploy to GitHub Pages (`actions/upload-pages-artifact` + `actions/deploy-pages`, pinned by SHA like the rest).
- Pages must be enabled on the repo (source: GitHub Actions).

## Open points

- **Python docstrings with mdBook**: mdBook has no docstring plugin (mkdocstrings is MkDocs-only). Options: render docstrings to markdown with a small script or tool (pydoc-markdown, lazydocs) and include them as book pages; or build a pdoc HTML subtree and link to it. Prefer markdown pages, so search and theme stay unified. If this turns out to be painful, it is the one argument for revisiting MkDocs.
- Docstring coverage and style (Google / NumPy / reST) in `src/muelle`: probably needs a pass, possibly enforced by ruff's `D` rules.
- Action inputs generator: an existing tool (action-docs and similar) or a small Python script reading `action.yml` (no new runtime deps; `action.yml` parsing needs YAML, so it would be a dev dependency).
- Whether the README quickstart is generated from or checked against the docs, to avoid drift.
- URL: `haztecaso.github.io/muelle` for now. No versioned docs; the site follows `main`.

## Not in scope

- Versioned docs per release.
- Custom domain.
- Rewriting content beyond what the split needs.

## Done when

- README reduced to pitch + quickstart + links.
- `nix build .#docs` produces the site with generated options, action and Python references.
- PRs build docs and check links; `main` deploys to Pages.

## Comments

### 2026-11-04T22:30:41Z

Things that landed since this issue was opened and belong on the docs site:

- **Admin CLI** (PR #29, PR #32): `muelle status|releases|prune|teardown|rm|index|jobs|log`. The CLI reference can be generated from the argparse parser in `src/muelle/cli.py` (e.g. `muelle --help` and `muelle <cmd> --help` for each subcommand, or iterating over the subparsers) like the options and action references, rather than written by hand.
- **Guides**:
  - *Preview isolation* ([[010]]): why next and previews are untrusted, same-site content, host-only cookies for the gate, a separate registrable domain for untrusted branches. Currently a README section, and a natural fit for "Guides: gating previews".
  - *Branch policy* ([[005]]): `prodBranches` and what it does and does not protect against (the branch comes from the HMAC-signed payload; becomes a real boundary with OIDC, [[002]]).
  - *Operating the host*: CLI usage, host jobs (`host-...` status/log/job files), `muelle-prune.timer`, where things live under `stateDir` (`status/` public, `jobs/` and `log/` not).
- **Explanation / security model**: security headers (`securityHeaders`, the CSP on the listing and `/status/`), and that `/status/<id>` deliberately carries no branch names (PR #32).
- **Reference**: the status file schema (`{id, state, message, url, updated}`) and the job file schema (`<stateDir>/jobs/<id>.json`: id, site, action, env, branch, sha, url, created).
- **Development**: the `lint` job now rejects non-SHA `uses:` ([[008]] / PR #26). The Pages workflow (`upload-pages-artifact`, `deploy-pages`) has to be pinned by SHA too, or it fails that step.

### 2026-11-04T23:24:14Z

More since the last comment, from PR #34 (released in v2.2.0):

- **Guide: following deploys in the listing** ([[001]], PR #34). The listing (`/`, `index.json`) shows, per site and for every env (prod included), the jobs that are building in CI, deploying, or failed in the last 7 days, each linked to its GitHub Actions run. Worth explaining:
  - why the optional `announce` (first step of the job) and `abort` (`if: failure() || cancelled()`) steps exist: the host only hears of a deploy once the build is done, so without them the listing shows a job only during the seconds of download and extract;
  - that both only warn on errors and never wait, so they cannot fail a build, and an older host answers `invalid action`;
  - that `abort` is ignored unless the newest job for that env/branch is still the announce of the same run (sha + `run_url`), so a host-side deploy failure keeps its own message;
  - which job is shown: the newest per `(site, env, branch)` for previews and `(site, env)` for prod/next, while queued/in_progress (up to 1h) or failed (up to 7 days); a newer job (successful deploy, teardown of the branch) replaces it;
  - that the page reloads every 15s while something is pending, and that the listing is static, so a pending job past its hour lingers until the next hook request or the daily `muelle-prune.timer`.
  - A full workflow example with announce/deploy/abort (the README has one; the docs site could show it as a tested snippet).
- **Reference: action inputs**: `action` is now `deploy | teardown | announce | abort`.
- **Reference: payload**:
  - announce/abort payloads: `env`, `branch`, `sha`, `run_url`, no `sha256`/`artifact_url`/`token`; response `{id, state, url}` with `state` `queued | failure | ignored`.
  - `run_url`: optional in every payload, must be `https://github.com/<the site's repo>/actions/runs/<digits>`. The client only sends it on github.com (GHES runs send none). Additive, no protocol bump; hosts that predate it ignore it.
- **Reference: file schemas** (update the ones listed above): the job file gains `run_url`; `meta.json` gains `run_url`, so deployed rows link to their run; `index.json` gains a `jobs` list (`id, site, action, env, branch, sha, url, run_url, state, message, updated, repo, prod`).
- **Upgrade notes** (a page per release could be useful): going from v2.0.0 to v2.2.0 on a host needs `previewVhostDefaults` renamed to `previewVhost` ([[013]], no alias), and sites that deploy prod from tags need `prodBranches = null` until [[014]], since the default `[ "main" ]` (PR #28) rejects tag names. Hit both while updating lambda.
