+++
title = "Missing assertions and unsafe defaults in the module options"
type = "bug"
origin = "explore"
created = 2026-12-17
labels = []
prs = []
+++

Found while checking the specs against the code. Capabilities: `operations/host-contract`, `deploy/deploy-protocol`, `previews/backup-previews`. The spec states the assumptions below as the operator's (host contract) or does not promise them; each could be checked or defaulted better.

- **Main host and destinations**: consider asserting that the main host's `previews.enable` needs `backups.destinations` for a good reason (the CLI validates `--destination`); today the comment at `tests/vm-executor.nix:93` says it only names it.

**Other option gaps and unsafe defaults**

- **Site helper timeout 120 s versus dump 3600 s** (`nix/modules/core/helper.nix:194-198` vs `src/muelle/wordpress.py:60-62`): the global `siteHelper.timeoutSec` binds first, so a database dump over two minutes is killed by systemd (the caller sees "closed the connection", a stale `db.sql.tmp` stays in the spool) and the six wp-cli calls of an inventory (up to 60 s each) can exceed it. Derive the wp-cli timeouts from the request's remaining time, give `dump` its own limit, or raise the default for backed-up sites.
- **`muelle-backup` is in group `muelle`** (`nix/modules/core/backups.nix:162-166`) to reach the helper sockets; that group also owns the agent socket and the root preview helper (`executors.nix:410`, `previews.nix:511`) and read access to `log/`, `jobs/`, `inventory/`. A compromise of borg or the backup user reaches a root helper. Use a dedicated group for the site helper sockets.
- **`services.muelle.enable` with `services.nginx.enable = false`** evaluates without error or warning, and a missing `security.acme.certs.<name>` for any `useACMEHost` is only caught when nginx starts. Assert both (and see the mention in the host contract). Same for an `accessLogFormat` nobody defined, which applies only to static prod vhosts (`accessLogFormat` is global).
- **No release check**: "NixOS 26.11 or later" is only a convention; add `lib.versionAtLeast config.system.nixos.release "26.11"` with a message (otherwise php-fpm settings fail later).
- **Local destination paths** must be added to `ReadWritePaths` of four backup units by hand (`backups.nix:81`, `tests/vm.nix:149-155`); derive them from destinations whose `repo` starts with `/`. The preview store unit has no sandbox, so local repos work there but not in the backup units.
- **`hookRateLimit` is keyed on `$binary_remote_addr`** with no real-IP handling (`nginx/default.nix:356`, `373`): behind a CDN or reverse proxy all CI requests share one bucket (20 requests a minute, burst 5) and deploys fail with 503. Document or key it on a configurable variable.
- **Unnamed sites in assertion messages**: the duplicate `previewApex` and duplicate `appName` messages do not name the sites; "no sites declared (e.g. services.muelle.static.sites)" names one kind; `backups.nix:113` and `231` name a WordPress option in a core message.
- **`/status/` drops the server-level `X-Robots-Tag`** (`nginx/default.nix:379-386`, `add_header` inheritance) while the listing carries it.
- **A missing secret file stops the whole receiver unit** (`units.nix:368`), so every site's deploys, not just one's; document, or consider a unit per site.
- **`defaultTtlSeconds` is not validated**: see [[051]].

Related: [[043]], [[045]], [[046]], [[052]], [[062]], [[063]], [[064]].

## Comments

### 2026-12-23T00:59:43Z

Phase 7 of `baseline-specs` fixed the findings of items 054, 062, 063 and 064 and the Nix half of 061: `appName` restricted and checked against service accounts, executor assertions on every host, the two static assertions, an age on the pending rule. What remains here is not fixed by them.

### 2026-12-23T01:11:10Z

Not fixed by phase 7 of `baseline-specs`: a `previewApex` that equals another static site's `domain` or `previewApex` is still accepted (only equality with the host domain is checked); the appName reserved list holds only the accounts muelle and the module declare (not `acme`, `sshd` or MariaDB reserved words, which would break the unquoted GRANT).

### 2026-12-25T22:14:48Z

backups-and-previews-fixes, phase 3: the helper timeout bullet and the dump budget are fixed: siteHelper.dumpTimeoutSec (default 3600) bounds the dump, the helper stops each action at its budget and cleans up, RuntimeMaxSec is the longest budget plus 30 s. The other bullets remain.

### 2026-12-25T23:16:22Z

backups-and-previews-fixes, phase 4: the group bullet is done: the site helper sockets belong to the new muelle-site group (members muelle and muelle-backup); muelle-backup no longer belongs to muelle. The dedicated group bullet is closed; other bullets remain.
