+++
title = "Stack components: decouple php/mysql/node/postgres"
type = "idea"
origin = "manual"
created = 2026-12-10
labels = ["roadmap"]
github = 66
+++

## Context and goal

Decouple **stacks** into reusable **components** that compose a kind: `webserver` (nginx), `runtime` (php-fpm, node...), `database` (mysql, postgres), `files` (data paths). Each component brings its own backup, restore and ephemeral-environment steps. A WordPress backup = `database(mysql).dump` + `files(paths)` through the backup store; a future node+postgres app reuses `files` and adds `database(postgres)`. The kind only declares its composition and specific hooks (e.g. siteurl override for WordPress previews).

ADR 0001 status: coupled for now, **planned for when a second stack is added**.

Blocked by [[016]] (done).

## Open decisions

- Trigger: the first non-PHP kind, or earlier if WordPress phases start duplicating mysql/php logic.
- Nix side (component submodules) and Python side (`components/`) boundaries.

## When starting this issue

- [ ] Refresh this issue's context with what the blocking issues actually resolved and implemented.
- [ ] Review ADR 0001 (decoupling): does this phase couple something new, or is it time to decouple something?
- [ ] Review `docs/src/explanation/host-contract.md` and update it with any new host assumption.
- [ ] Resolve the open decisions above (or record why they are deferred) before implementing.


## Release impact

Probably breaks host options or files. Per the versioning policy in [[032]]: ship the new behaviour in a v4.x minor alongside the old one, deprecate the old one with a warning, and remove it in v5.

## Comments

### 2026-12-10T15:00:38Z

From [[016]] (PR #72): the WordPress kind is split as `nix/modules/wordpress/{default,vhost,php,db}.nix`. `php.nix` (pool) and `db.nix` (MariaDB database, socket-auth user, `mysqlBackup`) hold no WordPress logic and are the natural seeds of the `runtime` and `database` components; `vhost.nix` mixes the generic PHP webserver part with WordPress rules (deny paths, Converter for Media, page cache). muelle now targets NixOS 26.11, so pools use the attrset form of `phpOptions`.

### 2026-12-25T23:02:49Z

Second stack arrives with [[076]] (node kind: code from CI, state on the host, migrations as a transition). Decided there: implement the node kind on its own first, with its Nix split by component as `wordpress/` is, and generalise into components once a second or third use case needs the same pieces. The exploration adds two axes this item did not have: **code source** (CI artifact vs code that is part of the state on disk) and **transition** (snapshot, stop, migrate, flip, start, health check, rollback); and a requirement on the database component: a pre-deploy snapshot kept with the release it replaces.
