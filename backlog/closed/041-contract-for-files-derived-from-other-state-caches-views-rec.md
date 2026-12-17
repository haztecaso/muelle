+++
title = "Contract for files derived from other state (caches, views, records)"
type = "idea"
origin = "manual"
created = 2026-12-11
labels = [
    "roadmap",
]
github = 88
prs = [
    90,
]
closed = "implemented"
closed_at = 2026-12-11
+++

## Context and goal

Several files under `<stateDir>` are written once and read much later as if they were current: the site inventory, the backup inventory and its repository sizes, and the listing. Each has its own refresh policy (timer, event, on demand), none states how old is too old, readers never look at `generated_at`, and fields that depend on the clock (`age_seconds`, `stale`, the listing's job filter) are frozen at write time. Found through [[038]] (`muelle backups` keeps exiting 0 after backups stop) and [[036]] (`success` is written before the listing is refreshed). The web UI ([[020]]) and the phases that act on this data ([[024]], [[028]], [[039]]) will make it worse if the contract is not fixed first.

Goal: say what is a **record**, what is a **derived view** and what is a **cache**, give caches one contract and one small implementation, and stop using caches as the input of decisions.

## Classification (today)

- **Records, not caches** (written by whoever produces the fact; nothing recomputes them): `status/`, `jobs/`, `spool/`, each slot's `meta.json`, `backups/<site>.run.json`, `backups/_compact.json`. No change.
- **Derived view, rebuilt whole:** the listing (`index.json`/`index.html`). Stays outside the cache helper; its clock-dependent part (the `MAX_AGE` filter of jobs applied when rendering) is an open decision below.
- **Not worth caching:** the static-site inventory (slots, previews, disk usage, last job). It is read from disk in milliseconds, and no event refreshes it today. It becomes computed on demand.
- **Real caches** (expensive, or behind a privilege boundary): the WordPress inventory (helper + wp-cli), the per-site backup inventory and the repository stats (borg over SSH, readable only by the backup identity; the `muelle` user cannot compute them).
- **Already right:** the deletion of orphaned archives recomputes `orphans()` live instead of trusting the cache.

## Proposed contract

1. **Anything that depends on `now` is computed when reading**, never when writing. A cache stores facts with timestamps (`last_time`); `age_seconds`, `stale`, `expired` are derived by a pure function of (entry, config, now), tested with a fixed clock.
2. **Every cache declares its `max_age`** and its refresher (which identity writes it). Readers report the age of what they show and treat data older than `max_age` as *unknown*, not as good.
3. **A failed refresh never overwrites the last good value.** The entry keeps the value and records `attempted_at` and the error, so a failure is visible and a timer that stops firing is detectable.
4. **Decisions read live.** Deletion, restore, update and rollback never act on a cache; display, alerting and the UI may.
5. **One refresh path per cache,** with a per-key lock (two refreshes never overwrite each other with the older result), called by every event that changes the data, plus a timer as a safety net.
6. **Caches of removed sites are collected** (`gc`), and a configuration switch that changes the sites or destinations refreshes them.

## Design sketch

Composition, not an abstract class: what varies between caches is `collect` (how to get the data) and `view` (what is derived on read). Everything else is shared in a small stdlib-only `muelle/cache.py`:

- `Spec(name, max_age, refreshed_by)`: declared next to the module that uses the cache, also the source for docs and for a possible `muelle cache` command.
- `Entry[T]`: `value` (last good), `generated_at` (last success), `attempted_at`, `error`; `age(now)` and `fresh(now, max_age)`.
- `Cache[T](config, spec)`: `read(key)` (never raises; missing or unreadable is an empty entry), `refresh(key, collect, now)` (per-key lock; keeps the old value on failure), `keys()`, `gc(alive)`.
- Views are plain functions `(Entry, Config, now) -> dict` in each domain module.
- The privilege boundary is not a mechanism: readers call `read` + `view`, only the owning identity calls `refresh`. `Spec.refreshed_by` documents it.
- Invalidation: explicit calls to one refresh function per domain from the places that change the data, not an event bus (about five call sites).

Rejected: an ABC with a template method (a subclass per cache just to fill two functions), a `@cached` decorator (in-memory, no persistence or identity), SQLite (atomic and concurrent, but files are inspectable with `cat`/`jq` and servable by nginx; reconsider if the UI needs queries), a `Protocol` for sources (one `collect` function is enough until a cache has several).

## File format

The cache files are internal, so the shape can change. Proposal: a versioned envelope separate from the domain data,

```json
{"version": 1, "generated_at": "…", "attempted_at": "…", "error": null, "data": { … }}
```

Advantages over today's flat files: the cache's own fields cannot collide with the domain's (`error` already means two things), the last good `data` survives a failed refresh, and a `version` allows migrating a cache or simply discarding and rebuilding it. `muelle inventory` and `muelle backups` print the view (domain data plus `cache: {generated_at, age_seconds, fresh, error}`), so their JSON changes too.

## Steps

- [ ] **[[038]], with `cache.py`:** migrate the backup inventory (`last_time` stored; `age_seconds` and `stale` computed on read; `muelle backups` says "not refreshed since …" and exits 1 past `max_age`). Repository stats keyed per destination and refreshed at the end of a per-site run too (the second half of [[038]]).
- [ ] Site inventory: static sites computed on demand, WordPress through `Cache`; one refresh function called after the events that change it; the timer stays as a safety net.
- [ ] `gc` of caches of removed sites, and a refresh after a switch that changes sites or destinations.
- [ ] Listing: decide the clock-dependent job filter (see open decisions); [[036]] (order of `success` and listing refresh) stays its own issue.
- [ ] Docs: `reference/files.md`, a principle in `architecture.md` ("decisions read live"), `upgrading.md`, and a short ADR that points here.

## Open decisions

- Envelope shape: the versioned nested one above, or flat?
- `max_age` of each cache, and what readers do past it: exit 1 with a distinct message ("unknown"), or only a warning for display-only readers.
- Listing: filter pending/failed jobs when reading (nginx serves a static file, so a render-time filter is the only option without a server), or keep rendering on events and on the daily prune and accept up to a day of lag.
- A `muelle cache` command (status, refresh, gc) or leave it to the existing commands.
- Does a failed timer unit surface anywhere (systemd failed state is the only signal today)?

## When starting this issue

- [ ] Refresh this issue's context with what the blocking issues actually resolved and implemented.
- [ ] Review ADR 0001 (decoupling): does this phase couple something new, or is it time to decouple something?
- [ ] Review `docs/src/explanation/host-contract.md` and update it with any new host assumption.
- [ ] Resolve the open decisions above (or record why they are deferred) before implementing.

## Release impact

The cache files are internal, but the JSON printed by `muelle inventory` and `muelle backups` is documented and changes shape; neither is one of the two public interfaces of the versioning policy (module options, action/payload), so this fits a v4.x minor with a note in `upgrading.md` for operators who parse that output (for example a monitoring check). Exit-code semantics of `muelle backups` get stricter (a stale cache now fails), which is the point of [[038]].
