+++
title = "Socket-activated site helper + on-demand site inventory"
type = "idea"
origin = "manual"
created = 2026-12-10
labels = [
    "roadmap",
]
github = 53
prs = [
    75,
]
closed = "implemented"
closed_at = 2026-12-10
+++

## Context and goal

Some actions must run as the site's own user: wp-cli needs it because MariaDB authenticates by `unix_socket`. muelle units run as `muelle` with `NoNewPrivileges=true`, so sudo is not possible. This issue adds a **generic socket-activated site helper** and its first action, an **on-demand WordPress inventory**, plus an inventory of static sites (collected directly, no helper) behind the same command. Status: **decided**, part of phase 1.

Blocked by [[016]].

## Options considered

| Option | Verdict |
|---|---|
| sudo rules | no: weak argument filtering, SUID, no sandbox, requires dropping `NoNewPrivileges` |
| worker as root dropping privileges | no: full blast radius |
| polkit + `systemctl start unit@params` | no: awkward parameter passing, polkit dependency |
| **socket-activated helper** | **yes** |

## Design

- Per site: `muelle-site-<name>.socket` (and template `muelle-site-<name>@.service`) with `ListenStream=/run/muelle/site/<name>.sock`, `SocketGroup=muelle`, `SocketMode=0660`, `Accept=yes`; the service runs as the site user, sandboxed, with `MemoryMax`/`CPUQuota`/timeouts, logs in the journal.
- Authorization is the socket file's permissions. The helper reads one JSON request and accepts only a whitelist of actions registered by the kind, with validated parameters.
- First action, `inventory`: core version and pending updates, plugins and themes (versions, updates), `wp db size`, disk usage (`du` of the root), `wp core verify-checksums`.
- Cache: `<stateDir>/inventory/<site>.json` with `generated_at`. Sources: a daily timer; `muelle inventory [site] [--refresh]`; later consumers ask for a `max_age` and force a refresh when stale.
- Check that muelle units' sandboxing allows `AF_UNIX` connections to `/run/muelle/site/`.
- `host-contract.md`: document wp-cli and the helper.

## Decisions (taken when starting, with the maintainer)

- **Registry in the config JSON, one collection with a `kind` discriminator.** `sites` carries every registry entry, not only those with `deploy`. Python: an abstract `Site` (name, kind, domain, prod_url) with optional capability components, `deploy: Deploy | None` (today's CI fields: repo, envs, prod_branches, public_apex, preview_ttl_days, artifact_url_prefix) and `helper: Helper | None` (user); subclasses per kind (`StaticSite`, `WordPressSite` with `root`, `app_name`), parsed through a kind → class table. Inheritance for what a site is, composition for what muelle does with it. Consumers of deploy fields use `site.deploy.*` and `config.deployable`.
- **Nix side:** registry entries gain `helper = nullOr { user }` and `settings` (kind-specific JSON fields, opaque to core, so core still never reads a kind's options). `config-parity` checks each kind against its dataclass.
- **Validation:** stdlib only for now: unknown kind and missing/extra keys fail with a clear error; the helper request is validated strictly (whitelisted action, typed parameters, no unknown keys). Pydantic is to be decided in [[020]], together with the web stack and the split between the stdlib-only client (the action runs it from `PYTHONPATH` without installing anything) and the host side.
- **Units declared by core** (`core/helper.nix`) for every registry entry with `helper`: the socket listens, the template service defines the process (user, sandbox, limits). Kinds only set `helper.user`.
- **Limits are global options with defaults:** `services.muelle.siteHelper.{memoryMax = "512M"; cpuQuota = "50%"; timeoutSec = 120; maxConnections = 4;}`.
- **CLI: `muelle inventory [site] [--refresh]`**, generic over kinds; `muelle wp …` stays free for WordPress-only actions ([[027]]).
- **Static sites get an inventory too**, computed directly by muelle (it owns their files): per slot branch, sha, deployed_at, release count, disk bytes, file count of the current release, `expires_at` for previews; per site total disk bytes, preview count and last job.
- **Cache written by the caller** (CLI/timer, as `muelle`), since the helper runs as the site user and cannot write `stateDir`. Common envelope (`site`, `kind`, `generated_at`), one `Inventory` subclass per kind. WordPress sections fail independently (each carries its own `error`).
- **Helper sandbox:** `root` read-only (inventory does not write), private `HOME`/`WP_CLI_CACHE_DIR`, network allowed (update checks reach api.wordpress.org).
- **Protocol:** one JSON request line, one JSON response, then close.
- Additive: ships in a v4.x minor; the config JSON is internal.

## Verification

VM subtest: `muelle inventory --refresh` returns valid JSON for a static and a WordPress site (the latter over the socket); a user outside the `muelle` group cannot connect.

## Comments

### 2026-12-10T15:00:35Z

Notes from [[016]] (PR #72) that land here:

- **Python side moved here:** `muelle/kinds/wordpress.py` was deferred from [[016]], to arrive with the code that uses it.
- **WordPress sites are not in the config JSON yet:** `core/settings.nix` only emits sites with the `deploy` capability. The helper needs WordPress sites there (or in its own JSON), with at least `kind`, `domain`, `root` and `appName`.
- **The `inventory` capability already exists** in `core/registry.nix` and every WordPress site has it; its description says it is served by the site helper. Update it when the helper lands.
- wp-cli is installed when there are WordPress sites; the database user of each site authenticates through the unix socket as the site's system user (`appName`), so the helper must run wp-cli as that user.
