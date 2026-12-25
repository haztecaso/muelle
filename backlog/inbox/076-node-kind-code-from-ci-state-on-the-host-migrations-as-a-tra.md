+++
title = "Node kind: code from CI, state on the host, migrations as a transition"
type = "exploration"
origin = "explore"
created = 2026-12-26
blocked_by = [45]
labels = []
prs = []
+++

## Context

muelle has a kind whose code comes from CI and has no state (static), and a kind whose code is part of its state on disk (WordPress: core, plugins and themes change in place, plus MariaDB and uploads). This item is the third combination: **code from CI, state on the host, and a transition (migrations) that ties a release to the shape of its state.** The motivating case is a Next.js + Payload CMS app with SQLite and an uploads directory, today deployed by an rsync script with ssh and sudo, without atomic releases, and backed up by a file-level copy of a live SQLite file.

```
               code source
               ci             disk
             +--------------+--------------+
 state  none | static       |      -       |
             +--------------+--------------+
  db + files | node (this)  | wordpress    |
             +--------------+--------------+
```

CI owns the code, the host owns the state, muelle owns the transition between them.

## Decisions (taken in the exploration)

1. **Vocabulary and transition are designed generically on paper** (release, state, transition), but **implemented only for this kind**: one adapter until a second user exists (ADR 0001). Generalising is a separate task with an explicit trigger: the second or third use case, most likely WordPress updates with rollback ([[028]]); see [[030]] for stack components. It includes future composition: sub-options or components for the database, framework-specific parts, or composite kinds.
2. **Kind `node`**: `services.muelle.node.sites.<name>`.
3. **Only prod state is authoritative and backed up.** The state of `next` and of CI previews is disposable, derived from prod, and has no backups, restore or retention of its own.
4. **First change: prod and `next`.** Per-commit previews come in a second change (dynamic instances, per-preview secrets, restricted network for code from any branch).
5. **Hybrid contract.** The NixOS module declares *what*: the site user, writable paths, data directory, ports, resource limits, hardening, secrets. The artifact declares *how*, in a manifest: `start`, `migrate`, `health`, and the paths relative to the release that must be writable (e.g. `.next/cache`, redirected into state). The artifact never controls the user, the listen address, ports, limits or secrets. No `schema` command: see 10.
6. **TCP ports, not unix sockets.** Next.js's standalone `server.js` only reads `PORT` and `HOSTNAME`, and a custom server cannot be used with standalone output. One port per site and environment declared in Nix, always bound to `127.0.0.1` (muelle sets `HOSTNAME`), with an assertion that no two node sites or environments share a port. That any local process can connect is an accepted risk, stated in the host contract, as is the operator's duty to keep ports free of other services.
7. **One `environmentFile` per environment**, with an assertion that the `next` file is not the same path as the prod one (`next` runs code from a non-prod branch).
8. **Service control through polkit**: the module enables `security.polkit` and declares a rule that lets `muelle` start, stop and restart only `muelle-node-*.service`. The whole transition stays in the worker. New host-contract assumption.
9. **The backup archive includes the current release** (code, database dump and files) and records its commit. Restores are self-contained, even when the host or the CI artifact (short retention) is gone; borg deduplication makes archives with an unchanged release cheap.
10. **Pre-deploy snapshot kept next to the release it replaces**, pruned with it (`keepReleases`). Rolling back to release R means making R current and restoring the snapshot taken when R stopped being current; later writes are lost, and the command says so. Restores never compare schema versions because code and state come back together.
11. **`next` is derived again on every deploy to it**: a consistent copy of the prod database (`VACUUM INTO` for SQLite), then `migrate` with the `next` release. Each deploy to `next` rehearses the deploy to prod against current prod data. Prod's uploads are mounted read-only in `next`; uploads in `next` fail (a writable ephemeral layer comes with previews).
12. **Banner and reset in `next`.** The backup-preview banner (shadow root, `sub_filter` on `</body>`) is reused with a text saying that `next` is ephemeral and its state is replaced from prod on every deploy. A reset (derive `next` again without a deploy) is a host job, like the `host-*` jobs of the admin CLI, serialised by the site lock, and can be started from a button in the banner (`POST /__muelle/reset` on the `next` vhost), a button in the listing, and the admin CLI. The browser buttons make **the gate authorise a write** for the first time: check `Origin` and require a custom request header against CSRF, and state the gate's new duty in the host contract.

The CI action and the payload are unchanged: reset and rollback are host jobs, not protocol actions.

## Transition

```
 snapshot-db -> stop -> migrate -> flip current -> start -> health
      |                    |                                  |
      +------ rollback <---+------------- failure <-----------+
```

`snapshot-db` and `migrate` run as the site user through the site helper; stop and start go through polkit; flip and health check are the worker's.

## Open questions for the plan

- **Manifest shape**: file name, commands as argv arrays run with the release as working directory and the declared package on `PATH`, health path and timeout, writable paths.
- **Artifact format**: muelle keeps refusing symlinks and hard links, and pnpm's `node_modules` is full of symlinks. CI flattens it (`node-linker=hoisted` or `cp -L`); check what `actions/upload-artifact` does with symlinks. Standalone output keeps the file count under `maxArtifactFiles`.
- **Secrets in the site helper**: `migrate` needs the app's secrets, so the helper needs an `EnvironmentFile`. First helper that touches secrets: spec it.
- **Backup consistency**: a database dump with `VACUUM INTO` needs no stop; decide what consistency is promised between the database and the uploads directory (the maintenance modes of WordPress do not map one to one).
- **Banner and React hydration**: the banner has only been used on WordPress. Next.js hydrates the whole document; verify with an end-to-end test that the injected script and element cause no hydration errors (fallback: attach to `document.documentElement` after `load`).
- **Native modules**: prebuilt binaries (e.g. `sharp`, `libsql`) built on the CI runner must load in the Node of the NixOS host; cover it in the VM test.
- Which hardening settings the node runtime needs off (`MemoryDenyWriteExecute` breaks V8's JIT).

## Before starting

- Finish the change `backups-and-previews-fixes` (it touches the site helper, the backup run and the config JSON this kind builds on).
- [[045]]: a redeploy of the served commit is not atomic, which for an app removes the code of the running process; a failed first deploy leaves an orphan slot.
- Worth doing first: from [[060]], move the slot and release helpers into a `layout.py` and merge `config.KINDS` with `helper.ACTIONS`; from [[003]], the release-based rollback, which shares code with the transition's own rollback. [[002]] (OIDC) gains weight: with this kind, a deploy runs code on the host as the site user, so the site secret is worth more than with static sites.
- Related: [[032]] (roadmap), [[035]] (retire whole-host backups once this kind backs up its own state).
