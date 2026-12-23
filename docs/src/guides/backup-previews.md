# Backup previews and executors

> **Experimental.** The options, the `muelle preview` commands and the job API may change in minor releases.

A backup preview is a temporary copy of a WordPress site as of one of its
backups, served at its own URL and removed when its time is up. Use it to
look at an old state (what did the page say last Tuesday?) or to test that a
backup restores, before touching production. How it works and why:
[ADR 0003](../explanation/decisions/0003-executors-and-previews.md).

It needs [backups](backups.md) and an **executor**: the host that runs
previews. That is the host itself, or another one.

## On one host

```nix
services.muelle = {
  agent.enable = true;
  agent.previews.enable = true;   # run previews here
  previews.enable = true;         # serve them and add `muelle preview`
};
```

Then:

```sh
muelle preview start blog                 # the latest archive known, in the first destination
muelle preview start blog wordpress_blog_20261211T043730Z --ttl 2h --destination nas
muelle preview list                       # label, archive, time left (as JSON)
muelle preview extend blog-deba29 1h
muelle preview stop blog-deba29
```

`start` prints the URL, `https://<label>.<domain>/`, behind `gateVhost`
like the other previews. Starting takes from a few seconds to minutes
(importing the dump); a second `start` of the same archive returns the running
preview. `--ttl` defaults to `previews.defaultTtlSeconds` (1 h) and is capped by
`previews.maxTtlSeconds` (24 h); `extend` counts from now. A timer checks every
minute, so an expired preview may live up to a minute longer.

The preview of an archive has the label `<site>-<six hex digits>`, a hash of the
archive's name: the same archive always gets the same URL, so starting it twice
finds the first one, and the date of the backup is in the banner. The first DNS
label of a hostname is at most 63 characters, so site names longer than 56 cannot
have previews.

## What you get, and what you do not

- The **site as of the archive**: its files (without what `defaultExcludes` left
  out: caches, `uploads-webpc`; images fall back to the originals) and its
  database, restored into an empty MariaDB.
- **Maintenance mode** is hidden: a backup taken while the site was in maintenance
  mode (`backup.maintenanceMode`) carries `.maintenance`; the preview shows the site.
- **Logins** are the site's own: the users and password hashes of the backup.
  The gate in front of the URL is separate.
- **A banner** on every HTML page says it is a backup preview, of which archive
  and how long is left. It is a small square in the bottom left corner that
  does not cover the page; hover it (or tap it) to open the card with the details.
- **No network.** php-fpm and the database run without any: mail is not sent,
  payment and webhook calls fail, plugins cannot phone home or purge a CDN.
  Features that need an outside service will not work in a preview.
- **Same permissions as on the real site, but nothing is kept.** You see the
  same menus, pages and theme panels as your user does there, and you can save
  changes in the admin, but they land in a scratch layer and a database that are
  deleted with the preview: the archive is mounted read-only and nothing leaves
  the host. A preview is for looking, not for restoring: a restore always starts
  from the archive, never from a preview. The generated configuration sets
  `DISALLOW_FILE_MODS`, `DISALLOW_FILE_EDIT`, `AUTOMATIC_UPDATER_DISABLED` and
  `DISABLE_WP_CRON`, and a must-use plugin turns off mail.
- **URLs** in the site are rewritten to the preview's host in HTML, CSS, JS and
  JSON, so links and assets keep working.
- The **content security policy** of the site is hidden in a preview: the banner
  could not load otherwise.

Things that often break and that muelle does not handle: WordPress multisite,
caching drop-ins (`advanced-cache.php`, `object-cache.php`: the preview sets
`WP_CACHE` to false, but a drop-in that is there may still load), security plugins
that reject unknown hosts, redirect plugins with absolute URLs, fixed cookie
domains, CDNs serving assets from another host, `HSTS` for the production host.
Look at the page in the preview before trusting it.

## On another host

The executor can be another host: the agent runs there and the main host sends
jobs to it. The traffic is mutual TLS with self-signed certificates that each
side pins, so there is no CA and no DNS to set up. The agent's host does not
need to be a muelle host (no `services.muelle.enable`, no domain, no vhosts):
it needs the backup `destinations` (it holds the repositories' secrets) and
`services.nginx` to serve its previews to the main host.

On the main host, create both pairs:

```sh
muelle certs main --dir /var/lib/muelle-keys
muelle certs agent --dir /var/lib/muelle-keys --host agent.example.com
```

Copy `agent.crt`, `agent.key` and `main.crt` to the agent host (the key stays
there); keep `main.crt`, `main.key` and `agent.crt` on the main host. The agent's
certificate must name what the main host connects to as a DNS name: nginx checks
it when proxying previews.

```nix
# the agent's host
services.nginx.enable = true;
services.muelle = {
  backups.destinations.nas = { /* same as on the main host */ };
  agent = {
    enable = true;
    listen = "0.0.0.0:8443";        # open it in your firewall for the main host only
    certFile = "/var/lib/muelle-keys/agent.crt";
    keyFile = "/var/lib/muelle-keys/agent.key";
    clientCertFile = "/var/lib/muelle-keys/main.crt";
    previews.enable = true;
    previews.dataListen = "0.0.0.0:8444";   # previews, to the main host
  };
};

# the main host
services.muelle = {
  executors.far = {
    address = "agent.example.com:8443";
    dataAddress = "agent.example.com:8444";
    certFile = "/var/lib/muelle-keys/main.crt";
    keyFile = "/var/lib/muelle-keys/main.key";
    serverCertFile = "/var/lib/muelle-keys/agent.crt";
  };
  previews.enable = true;
  previews.executor = "far";
};
```

The files are read by the `muelle` user (and the agent's unit runs as it): they
must not be in the Nix store. Pinned certificates expire: `muelle certs` makes
them last ten years, and rotating one means replacing it on both sides.
`insecureTransport = true` (on both sides) serves plain HTTP, for a network that
already authenticates and encrypts both ends; the job API starts previews that
expose backup contents.

A switch restarts `muelle-agent.service` (jobs in flight fail with `agent
restarted`) but never a running preview.

## Security notes

- The agent runs a fixed list of actions (`preview.start`, `stop`, `extend`,
  `list`); a request cannot name a command, a path outside the site's `root` and
  `dump_dir`, or a destination the host does not have.
- The previews of one executor run as the same user: they are isolated from the
  host, not from each other.
- An executor that runs previews holds the secrets of the backup repositories.
- A mounted archive does not lock the repository (`--bypass-lock`), so backups
  keep running; deleting that very archive (a prune) while it is mounted makes the
  preview return I/O errors.
