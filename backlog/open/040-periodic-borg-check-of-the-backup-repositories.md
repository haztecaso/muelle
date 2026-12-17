+++
title = "Periodic borg check of the backup repositories"
type = "idea"
origin = "manual"
created = 2026-12-11
labels = ["roadmap"]
github = 87
+++

## Context and goal

Nothing schedules `borg check` today. A backup that cannot be read back is worth nothing, and muelle uses **one shared repository per destination**, so a corrupted repository affects every site (accepted in [[021]], rounds 1-2). A periodic integrity check would catch bit rot or truncated uploads before a restore needs the data.

Split out of [[021]]; not covered by [[037]]. Low priority, not blocking any phase.

## Initial proposal (to review)

- `borg check --repository-only` (cheap) on a timer, per destination, with the result in the backup inventory (`muelle backups`) and in its exit code, so the existing alerting picks it up.
- `borg check --verify-data` (reads and decrypts everything; over SSH it downloads the whole repository) only on demand or at a much lower frequency, never by default.
- `prune = "external"` destinations: the repository side owns the check, as it owns the prune; document the command, and do not schedule it from the web host.

## Open decisions

- Frequency, and whether the default is on or off.
- Where it runs for host-managed destinations (the backup identity, same lock as the backup units) and how it avoids colliding with `create`/`prune`/`compact`.
- How a failed check is reported (inventory field, exit code of `muelle backups`, alerts from [[029]]).
- Is it worth it when the storage already scrubs (ZFS, provider-side checks)? Possibly just documentation.

## When starting this issue

- [ ] Refresh this issue's context with what the blocking issues actually resolved and implemented.
- [ ] Review ADR 0001 (decoupling): does this phase couple something new, or is it time to decouple something?
- [ ] Review `docs/src/explanation/host-contract.md` and update it with any new host assumption.
- [ ] Resolve the open decisions above (or record why they are deferred) before implementing.

## Comments

### 2026-12-17T09:34:39Z

While checking the specs against the code: a destination that cannot be read currently replaces its last good facts in the site inventory, and orphans refresh only with the repositories (see [[048]]). A periodic borg check would add a third reader of the destinations; keep it in the units that hold the credentials and cache its result like the other facts.
