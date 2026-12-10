# Protocol versioning

The payload carries `protocol` (currently `1`) and the host rejects
protocols it does not speak, so a host and an action of different majors
fail loudly instead of half-working.

`protocol` is the compatibility signal between action and host, independent
of the package version: it changes only when the payload breaks, and then
the major version changes too. A major release that only breaks the NixOS
module options keeps `protocol`, so an action of the previous major keeps
working against the new host (see
[Versioning and pinning the action](../guides/versioning.md)). Additive
changes keep `protocol`: a new optional field (like `run_url`) is ignored by hosts that predate
it, and a new action (like `announce`) is answered with `invalid action` by
them, which the client handles.

Pushing a `vX.Y.Z` tag runs `release.yml`, which creates the GitHub release
and moves the floating major tag (`vX`) to it. Its notes have a **Host**
and a **CI action** section; the latter says when the action is unchanged
since the previous release. See
[Versioning and pinning the action](../guides/versioning.md) for how to
reference a release.
