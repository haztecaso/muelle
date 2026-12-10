# Host contract

What muelle assumes from the host it runs on and does not set up itself.
The operator's configuration provides all of it; muelle only reads it
through options. Every change that adds an assumption updates this page.

## NixOS, nginx and systemd

- The host runs NixOS 26.11 or later and imports
  `inputs.muelle.nixosModules.default`.
- nginx is managed by NixOS (`services.nginx`), and enabled by the
  operator. muelle adds virtual hosts and `appendHttpConfig` to it but
  leaves the rest of nginx alone. A log format named in `accessLogFormat`
  must be defined elsewhere.
- systemd runs the units muelle declares (`webhook.service`,
  `muelle-prune.timer`) and creates its directories through tmpfiles. The
  webhook daemon listens on `127.0.0.1:<port>`, which must be free.
- The clock is synchronised: payload timestamps may differ from it by at
  most `maxSkew` seconds.

## Certificates and DNS

muelle declares no ACME certificates and no DNS records; it only names
certificates in `useACMEHost`:

- `acmeHost`: a `security.acme.certs` entry covering `domain` and
  `*.<domain>`, with wildcard DNS for `*.<domain>` pointing at the host
  (next and previews are served at `<slot>-<site>.<domain>`).
- Per static site with a `domain`: the cert named by its `acmeHost`
  (default: the domain itself).
- Per static site with a `previewApex`: a cert of the same name covering
  `*.<apex>`, with wildcard DNS for it.

## The gate

`gateVhost` and `indexVhost` are the operator's: muelle merges them into
the vhosts it declares and does not know what they do. They must protect
`location /` only. `/hooks/` and `/status/` are separate locations of the
`domain` vhost and stay reachable from CI; a gate that covers them breaks
every deploy. See [Gating previews](../guides/previews.md).

## Network

- The `domain` vhost is reachable from CI runners over HTTPS.
- The host reaches `artifactUrlBase` (the GitHub API by default) over HTTPS
  to download artifacts.

## Secrets

Each site deployed from CI has a `secretFile` that exists on the host when
the webhook unit starts (e.g. an agenix secret). systemd reads it through
`LoadCredential`, so it can stay root-only.

## Admin CLI

The `muelle` wrapper runs as the `muelle` user: directly as root, and
through `sudo -u muelle` for other users, who need that permission.
