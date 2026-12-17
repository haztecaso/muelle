# Development

Client, receiver, worker, index and admin CLI are one Python 3.14 package
without runtime dependencies (`src/muelle`), managed with uv:

```sh
nix develop                 # uv + python 3.14 (or any uv install)
uv run pytest               # unit and property tests (tests/unit, tests/property)
uv run ruff check && uv run ruff format --check
uv run ty check
nix build .#muelle          # package, runs the unit tests with nixpkgs' python
nix build .#docs            # this site, into ./result
nix flake check             # also module eval tests, config parity, docs, links and the NixOS VM test
```

The NixOS module is in `nix/modules`: `core/` plus one directory per kind of
site.

- `core/`: the site registry (`registry.nix`), the CI options of sites
  deployed from CI (`ci.nix`), the config JSON and admin CLI
  (`settings.nix`), the systemd units (`units.nix`) and the site helper
  units (`helper.nix`), the backup options and units (`backups.nix`), the
  executors and the agent (`executors.nix`) and backup previews
  (`previews.nix`). Core reads sites
  only through the registry, never from a kind's options.
- `nginx/`: the `domain` vhost and what every vhost shares (headers, gate).
- `static/`: `services.muelle.static.sites`, with the prod, preview and apex
  vhosts of static sites.
- `wordpress/`: `services.muelle.wordpress.sites` (experimental). The
  options are in `options.nix`; the registry entry, users and assertions in
  `default.nix`; then one file per piece of a site: vhost (`vhost.nix`),
  php-fpm pool (`php.nix`), MariaDB database and user (`db.nix`), isolation
  between sites (`hardening.nix`) and managed must-use plugins
  (`mu-plugins.nix`). Keep PHP and MariaDB logic apart from
  WordPress-specific rules, so they can become reusable components.

A new kind gets its own directory and namespace
(`services.muelle.<kind>.sites`), imports `core/ci.nix` into its site
submodule if it is deployed from CI, and adds its sites to
`services.muelle.registryEntries`. See
[Architecture](explanation/architecture.md#kinds-and-the-registry).

Every assumption about the host (gate, certificates, DNS, services managed
by NixOS) is written down in the [Host contract](explanation/host-contract.md);
a change that adds one updates that page. Coupling to external technologies
follows [ADR 0001](explanation/decisions/0001-decoupling.md).

## Documentation

This site is [mdBook](https://rust-lang.github.io/mdBook/), built by
`nix/docs.nix`. Hand-written pages are in `docs/src`; the reference is
generated at build time, so nothing in it is written twice:

- NixOS options: `pkgs.nixosOptionsDoc` over the module.
- Action inputs and outputs: `action.yml`.
- Admin CLI: the argparse parser of `muelle.cli`.
- Python modules: the docstrings and signatures in `src/muelle`, one page
  per module. A new module must be added to `docs/src/SUMMARY.md`, or the
  build fails.

The generators are in `docs/gen/reference.py`. `nix flake check` builds the
site and checks its internal links with lychee (offline: external links are
not checked). Pushes to `main` deploy it to GitHub Pages (`pages.yml`).

## CI and releases

Work happens on short-lived branches (any name but `main`; `change/<name>` for
OpenSpec changes), merged into `main` with `scripts/land` (a merge commit). The checks live in `checks.toml`, in tiers by
cost; `scripts/check list` shows them and `scripts/check run` runs the ones the
changed files require. Git hooks (installed by `nix develop`, or `direnv allow`)
run them on commit and push, and `scripts/check doctor` verifies the setup. The
`ci` workflow runs the same manifest with the same script on `main` and on pull
requests (`lint`: tiers 0 and 1; `check`: tiers 2 and 3 and a smoke test of the
composite action).

Every third-party action, including `actions/setup-python` inside the
composite action and the Pages actions, is pinned by commit SHA (`lint`
rejects tag references); Dependabot bumps the SHAs and their version
comments, and `flake-update.yml` opens a weekly `flake.lock` PR that merges
itself when ci passes.

The whole repository follows semver, with two public interfaces: the NixOS
module options (**Host**) and the action inputs and payload (**CI
action**). A major release happens when either breaks; see
[Versioning and pinning the action](guides/versioning.md). Deprecate first:
new options ship in a minor next to the ones they replace, the old ones
warn, and removals are batched into the next major, each with an entry in
[Upgrade notes](guides/upgrading.md).

Production is a version tag. The maintainer runs `scripts/release`: it checks
that `main` is clean and every check passes, bumps the version and the
changelog with commitizen, tags the release and, after asking, pushes `main`
and the tag. `release.yml` creates the GitHub release
and moves the floating major tag. Its notes start with a **Host** section
pointing to the upgrade notes and a **CI action** section that says when
the action (`action.yml`, `muelle.client`, `muelle.protocol`) is unchanged
since the previous release; see [Protocol versioning](explanation/protocol.md).
