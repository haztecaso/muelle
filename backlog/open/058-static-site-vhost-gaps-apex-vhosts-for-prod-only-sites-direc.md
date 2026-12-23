+++
title = "Static site vhost gaps: apex vhosts for prod-only sites, directories without an index, name collisions, escaping"
type = "bug"
origin = "explore"
created = 2026-12-17
labels = []
prs = []
+++

Found while checking the specs against the code. Capabilities: `sites/static-sites`, `previews/preview-environments`. Each point is not promised by the specs until fixed.

- **A prod-only site with `previewApex` still gets the apex vhost** (`nix/modules/static/vhosts.nix:304` filters on `previewApex != null` only, while `:267` filters the preview vhost by `envs`): `next.<apex>` and `<hash>.<apex>` redirect (302) to a host that is not declared, or, with `publicPreviews`, serve a vhost over a missing directory. Filter the apex vhosts by `envs` too, or assert that `previewApex` needs a non-prod environment. The spec promises only that no host under the host domain is declared.
- **A directory without `index.html` answers 403, not 404** (`vhosts.nix:56`, `76`, `106`: `try_files $uri $uri.html $uri/ =404`). Add `index` handling or document.
- **The preview vhost serves any `[a-z0-9]+` slot** (`vhosts.nix:70`), not only `next` and eight hex digits, so unknown slots only 404 because no directory exists; `prod-` is excluded by a lookahead. The apex vhost accepts only `next` or eight hex.
- **`prod-<site>.<domain>` matches no muelle vhost** and is answered by whatever default server the host has, not a muelle 404: see the default-vhost assumption in the host contract.
- **Unescaped values in the nginx config**: `immutablePaths` allows `"`, `;` and `}` (`static/default.nix:80-83`, `vhosts.nix:31`) and header values are escaped only for `"` and `\` (`headers.nix:98`, `$` is interpolated by nginx). Escape or validate.
- **The apex redirect vhost** carries no noindex or cache header, and the operator must provide a certificate that covers `*.<apex>` (and the prod certificate must when `previewApex` equals `domain`): see the host contract.
- **`gateVhost` as a server-level `auth_basic`** would also gate `/hooks/` and `/status/` (inherited by locations without their own): muelle does not exempt them; the spec puts the duty on the operator.
- A `muelle-inventory.service` on a static-only host computes every static inventory and discards it (`cli.py:180-185`, `--refresh --quiet`): iterate only the cached sites when quiet (`inventory.py:446`, `460` tests `not StaticSite` where docs say "has a helper").

Related: [[033]], [[043]].
