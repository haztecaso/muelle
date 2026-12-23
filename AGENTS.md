# Agent instructions

muelle is a public, generic library. Never put an operator's specifics (host
names, IPs, networks, domains, site lists, users, backup destinations) in code,
docs, tests, commits or backlog notes; tests use `*.test` names. Everything is
in English. The Python package has no runtime dependencies (stdlib only).

## How work is organised

- **Backlog** (`backlog/`, managed with `scripts/backlog`): ideas, bugs, notes
  and explorations as markdown files. There are no GitHub issues or pull requests.
- **OpenSpec** (`openspec/`): specs of what muelle does and the changes that
  alter it, written with the `muelle-spec-plan` schema (glossary, specs, one
  plan). The project rules live in `openspec/config.yaml`, which the OpenSpec
  skills read; they are not repeated here. `GLOSSARY.md` is the project language.
- The usual path is explore, propose, apply, archive, land, but it is a
  guide: backlog items can be captured before, during or after an exploration,
  and a change may start from an exploration with no item. Archive on the
  branch, before `scripts/land`: the merge then brings the code, the promoted
  specs and the closed backlog items to `main` at once, and the checks of
  `land` run on that final tree.
- Work on a branch per change and merge it with `scripts/land` (a merge
  commit). Production is a version tag: only the maintainer runs
  `scripts/release`.
- Metadata is TOML (frontmatter included). Only OpenSpec's own files are YAML.

## Checks

`scripts/check list` says which checks exist, what they cost and when to run
them; `scripts/check run` runs the ones your changes require. Git hooks run
them for you and are installed by `nix develop` (`direnv allow`); verify with
`scripts/check doctor`.

## Never

Push to `main`, create a tag, run `scripts/release`, skip hooks with
`--no-verify`, or open GitHub issues or pull requests. Ask the maintainer.
