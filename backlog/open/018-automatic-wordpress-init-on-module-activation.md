+++
title = "Automatic WordPress init on module activation"
type = "idea"
origin = "manual"
created = 2026-12-10
labels = ["roadmap"]
github = 54
+++

## Context and goal

Initialize a WordPress site automatically **when the module is activated** and nothing exists yet: no files in the site root and no database with that name. Not a manual, imperative command. Independent phase: can be done any time after [[016]].

Blocked by [[016]] (done).

## Initial proposal (to review)

- A oneshot unit per site (`muelle-wp-init@<site>`) ordered before the php-fpm pool, running as root (or as the site user where possible).
- Copy core from `pkgs.wordpress` (reproducible, no network); later updates make it mutable through `wp core update`.
- `wp config create` with DB over the unix socket (`DB_HOST=localhost:/run/mysqld/mysqld.sock`, user `appName`, no password since `ensureUsers` uses `unix_socket`), then `wp config shuffle-salts`; ownership `appName:appName`, nginx read access.
- `wp core install` only when title/admin options are set declaratively (admin password from a secret file).

## Open decisions

- **Safety conditions.** "Empty root AND no database" must hold; any mixed state (files without DB, DB with tables but empty root) must fail loudly instead of initializing. What if the root is a mountpoint that failed to mount? Check with `ConditionPathIsMountPoint`/explicit checks?
- Does init run on every activation (idempotent no-op) or only the first time (stamp file)?
- Declarative `wp core install` or leave the install wizard to a human?
- Which WordPress version: the one in nixpkgs, or pinned/overridable?

## When starting this issue

- [ ] Refresh this issue's context with what the blocking issues actually resolved and implemented.
- [ ] Review ADR 0001 (decoupling): does this phase couple something new, or is it time to decouple something?
- [ ] Review `docs/src/explanation/host-contract.md` and update it with any new host assumption.
- [ ] Resolve the open decisions above (or record why they are deferred) before implementing.

## Comments

### 2026-12-10T15:00:37Z

From [[016]] (PR #72): muelle does not create a WordPress site's `root` nor install WordPress. The manual steps are documented in `docs/src/guides/wordpress.md` ("Installing WordPress"): `install -d` owned by `appName`, `wp core download`, and `wp config create` with `DB_NAME`/`DB_USER` = `appName`, empty password and `DB_HOST=localhost:/run/mysqld/mysqld.sock` (unix socket auth). They are the starting point for automating init here.

### 2026-12-17T09:34:39Z

Related finding: the managed mu-plugins unit is a one-shot that re-runs only when its options change, so WordPress installed after activation is not picked up until reboot or a manual restart; see [[055]]. An init step on activation would share that trigger.
