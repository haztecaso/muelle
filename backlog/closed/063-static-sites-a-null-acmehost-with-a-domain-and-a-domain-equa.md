+++
title = "Static sites: a null acmeHost with a domain and a domain equal to the host domain are accepted"
type = "bug"
origin = "explore"
created = 2026-12-17
labels = []
prs = []
closed = "implemented"
closed_at = 2026-12-23
+++

Split from [[053]] so that it can be fixed on its own. Capabilities: `sites/static-sites`, `sites/site-registry`.

- **Static `acmeHost = null` with a domain** is accepted (`nix/modules/static/default.nix:31-36` vs `vhosts.nix:48`): `forceSSL` with no certificate and no assertion. Make the type `str` or assert.
- **A static `domain` equal to `services.muelle.domain`** is not rejected and merges silently into the host vhost (`registry.nix:111`); only `domain` is compared, not `previewApex` or a `prodUrl` host. Add the host domain and the apexes to the uniqueness check.

Done when: both configurations are refused with a message that names the site and the option, with eval tests, and the specs say so.
