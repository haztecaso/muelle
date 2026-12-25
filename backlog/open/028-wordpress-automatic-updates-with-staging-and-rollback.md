+++
title = "WordPress automatic updates with staging and rollback"
type = "idea"
origin = "manual"
created = 2026-12-10
labels = ["roadmap"]
github = 64
+++

## Context and goal

**Automatic updates** of WordPress core, plugins, themes and translations with wp-cli, integrated with backups, checks and **automatic rollback**.

Blocked by [[017]] (done), [[023]], [[024]] and [[025]].

## Initial proposal (to review)

1. Fresh light backup (DB + `wp-content` without uploads).
2. Update in a **staging environment** created from that backup (the ephemeral environment primitive): `wp core update`, `wp core update-db`, `wp plugin update --all`, `wp theme update --all`, `wp language core update`.
3. Checks in `update` mode (strict): key URLs, no new PHP fatals in the pool log, checksums, e2e, visual diff vs prod.
4. If green, apply the same updates in prod and re-run the checks.
5. If prod checks fail, roll back automatically to the backup from step 1 (definitive restore).

## Open decisions

- **Disable manual updates once automatic updates exist?** (`DISALLOW_FILE_MODS` in prod, vs coexisting with updates from wp-admin.)
- Schedule, update policy (minor only, all, per-plugin pinning), maintenance windows.
- Paid/premium plugins that update outside wordpress.org.

## When starting this issue

- [ ] Refresh this issue's context with what the blocking issues actually resolved and implemented.
- [ ] Review ADR 0001 (decoupling): does this phase couple something new, or is it time to decouple something?
- [ ] Review `docs/src/explanation/host-contract.md` and update it with any new host assumption.
- [ ] Resolve the open decisions above (or record why they are deferred) before implementing.

## Comments

### 2026-12-11T09:43:19Z

Status update from the backups phase ([[021]], now closed):

- [[021]] shipped as PR #77/#84. The updates flow here relies on its `BackupStore` (create, list, info, prune). `mount` and `extract` are **not** there yet: they arrive with [[023]] and [[024]], which this issue already depends on.
- Step 1 ("fresh light backup: DB + `wp-content` without uploads") is not something [[021]] offers: archives are per site, full, with the kind's excludes. When starting this issue decide whether a "light" archive is a new backup mode (and how it is named and pruned so it does not mix with scheduled archives) or whether a normal backup is enough.
- The first real restore validation of the [[021]] archives will happen in [[023]]'s first preview, so this issue inherits that result (and the `uploads-webpc` exclude check) through [[023]] and [[024]].
- Also worth knowing: [[039]] (security checks, blocked by [[025]]) and [[031]] (history, blocked by [[021]] and [[025]]) reuse the same checks framework, so the `update` policy defined in [[025]] is shared.

### 2026-12-12T16:27:22Z

Context for the open decision *"Disable manual updates once automatic updates exist? (`DISALLOW_FILE_MODS` in prod, vs coexisting with updates from wp-admin)"*.

PR #98 adds two per-site options, `hardening.disableFileEdit` (default `true`) and `hardening.disableFileMods` (default `false`), set by a managed must-use plugin. `disableFileMods` is off by default and has a `TODO` in the code: it can become the default for the sites whose updates muelle manages once this issue is implemented. What we found while looking at it:

- `DISALLOW_FILE_MODS` blocks installing, updating and deleting from wp-admin **and** WordPress's own automatic updates. Without muelle updating the site, nobody does.
- wp-cli does not seem to be affected by the constant (third-party reports, no official statement), so wp-cli updates from a timer would keep working. **Verify it on a test site** before relying on it.
- It does not stop code already running in the pool, which can write the files directly; that needs root-owned code, a separate decision.
- **Paid/premium plugins and themes** (Lay Theme and its add-ons, Real Media Library, Forminator, MainWP, …) update through their own license, not wordpress.org, so wp-cli cannot update them either. With `DISALLOW_FILE_MODS` they could not be updated from wp-admin, so those sites cannot enable it until this issue defines how they are updated. That is the second open decision here, and it decides whether the constant can be the default or has to stay per site.
- wp-cli has no automatic rollback: the backup of step 1 and the post-update checks are the only safety net, as already proposed.

Suggested resolution for the first decision: set `DISALLOW_FILE_MODS` only on sites where all components update from wordpress.org (or are pinned), and keep it opt-in elsewhere.

### 2026-12-25T23:02:50Z

[[076]] designs a transition for the node kind (snapshot, stop, migrate, flip, start, health check, rollback) with generic vocabulary but a node-only implementation. A WordPress update is the same shape (snapshot, change the code, `wp core update-db`, checks, commit or roll back): when this item starts, it is the second use case that should trigger extracting the transition into a mechanism shared by both kinds, instead of writing a second one.
