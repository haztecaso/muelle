# 0003: Executors and backup previews

- Status: accepted (experimental surfaces: executors and previews may change in minors)
- Date: 2026-12

## Context

Heavy work should be able to run on another host, and the first such work is
the **backup preview**: a temporary copy of a site as of a backup, to look at
it before deciding to restore (#59, on executors, #58). muelle must not know
host names or networks, and a preview must not be able to hurt production:
it runs the site's own code on restored data.

Both were prototyped by hand on a host with real backups before this was
written; the findings are in the comments of #58 and #59.

## Decision

**Executors.** An executor is reached through an *agent* (`muelle-agent`) that
runs jobs of a fixed list of actions. A job is `{id, ts, action, params}`,
never a command; its state is a *record* (ADR 0002) kept by the agent
(`queued`, `running`, `succeeded`, `failed`) with a log, and the submitter polls
it. An id is created with `O_EXCL`, so it is used once, and a timestamp farther
than `maxSkew` from the agent's clock is refused.

**Transport.** One API, three ways to reach it:

- in the same process (tests);
- a unix socket (executor on the same host): the socket's permissions are the
  authorisation;
- **mutual TLS with self-signed certificates, each side pinning the other's**:
  no CA, no DNS, stdlib only. Certificate and key paths come from options and
  stay out of the Nix store; `muelle certs` creates them. They are valid for
  ten years by default and rotated by hand. `insecureTransport` talks plain
  HTTP and exists for networks that already authenticate and encrypt.

SSH with a forced command was prototyped too: it works and needs no new port,
but costs a key exchange per job and does not carry the preview traffic, so it
would have meant two mechanisms. Nor is it more asymmetric: in both cases the
agent only holds the main host's *public* credential.

**Privileges.** The agent is an unprivileged service that talks HTTP to other
hosts. What a preview needs (mounting an archive as the backup identity,
mounting an overlay, starting units as other users) goes through a root helper
on a unix socket only the `muelle` group reaches (the site helper has a group of its own, `muelle-site`). It
validates every parameter and writes files that *static template units* read;
no request value reaches a command line.

**What a preview is.** `muelle-preview@<label>.target`, where the label is
`<site>-<hash of the archive>` (six hex digits; also the first DNS label of its
URL, so it is short and the same for the same archive):

1. the archive, `borg mount`ed read-only by the backup identity (`CAP_SYS_ADMIN`
   only), with every file owned by the preview user;
2. an overlayfs over the site root, with an upper layer that also holds the
   generated `wp-config.php` prelude and a mu-plugin;
3. an ephemeral MariaDB (`--skip-networking`, no grants, a socket) that imports
   the dump the archive carries;
4. php-fpm and an nginx instance on a unix socket, in units with
   `PrivateNetwork=yes`: mail, payment APIs, webhooks, plugin phone-home and CDN
   purges go nowhere;
5. the host's nginx, which proxies `<label>.<domain>` to that socket behind
   `gateVhost`, and injects the banner and the URL rewrite with `sub_filter`.

Previews are *records* (`<scratch>/records`), written by the helper; what is
left of the time is computed when read. A timer sweeps every minute: it ends
what expired and removes what no record accounts for. `RuntimeMaxSec` of the
units is only the backstop.

**Choices made with the maintainer.** mTLS with pinned self-signed
certificates; certificates by path, with a generator; asynchronous jobs with
records; wp-admin login with the credentials the backup holds (no coupling to an
identity provider, ADR 0001); one executor for all previews
(`previews.executor`).

## What the spike changed

- `borg mount` holds a shared repository lock for as long as it is mounted, which
  fails every scheduled `create`, `prune` and `compact`: previews mount with
  `--bypass-lock`. A prune that deletes the mounted archive turns its reads into
  I/O errors; the TTL bounds that.
- `DynamicUser` implies a private `/tmp` and `/var/tmp`, and the units that make
  mounts must stay in the host's mount namespace. Previews run as one static user
  and the archive is mounted with `uid=`/`gid=` of that user, which also makes the
  dump readable.
- Excluding `uploads-webpc` from backups does not break images: the vhost muelle
  generates falls back to the original.

## Consequences

- An executor that runs previews holds the backup repositories' secrets.
- The previews of one executor share one user; the boundary is between previews
  and the host, not between previews.
- A preview does not isolate what WordPress itself shares between environments
  through *outside* services (SaaS APIs with callbacks): `PrivateNetwork` cuts
  them off, so those features simply fail in a preview.
- Plugins that need a network at run time, or that refuse unknown hosts, may not
  work in a preview; the guide lists the known breakages.
- Rotating a pinned certificate means changing both sides.
