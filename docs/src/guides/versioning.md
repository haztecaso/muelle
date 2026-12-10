# Versioning and pinning the action

The whole repository is released with semver tags (`v1.2.3`): the NixOS
module, the Python package and the action share one version. A floating
major tag (`v2`) follows the latest release of each major.

There are two public interfaces, and the major version changes when either
breaks:

- **Host**: the options of the NixOS module. Renamed or removed options
  need a change in the host configuration (see [Upgrade notes](upgrading.md)).
- **CI action**: the action inputs and the payload it sends. Breaking them
  also changes `protocol` (see [Protocol versioning](../explanation/protocol.md)).

Release notes have a section for each. A major that only breaks the host
says "CI action: no changes": the payload's `protocol` is the same, so
site repos keep working with an action of the previous major, and the
Dependabot bump to the new major is safe.

New options ship in minor releases next to the ones they replace; the old
ones warn as deprecated and are removed together in the next major.
Surfaces marked experimental in the [Upgrade notes](upgrading.md) may
change in minor releases until declared stable.

How to reference it, from most to least locked down:

- `@<commit sha> # v1.2.3`: immutable. Recommended, because the action is
  handed your `MUELLE_SECRET`. Let Dependabot bump the SHA and the comment
  together:

  ```yaml
  # .github/dependabot.yml
  version: 2
  updates:
    - package-ecosystem: github-actions
      directory: /
      schedule:
        interval: weekly
  ```

  Resolve a tag to its commit with
  `git ls-remote https://github.com/haztecaso/muelle 'refs/tags/v1.2.3^{}'`
  (the `^{}` matters: an annotated tag's own SHA does not work).
- `@v1.2.3`: readable, but tags can be moved.
- `@v1`: follows every compatible release automatically. Fine for repos you
  own when you trust the muelle repo as much as the host.

Never use `@main` outside of testing muelle itself.

Pin the flake input on the host the same way (`github:haztecaso/muelle/v1.2.3`
or a locked `flake.lock`). Across majors, read the release notes: update
the host configuration as the [Upgrade notes](upgrading.md) say, and the
action only when its section says it changed.
