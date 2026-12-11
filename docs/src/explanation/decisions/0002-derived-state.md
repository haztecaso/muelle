# 0002: Records, derived views and caches

- Status: accepted
- Date: 2026-12

## Context

Several files in the state directory are written once and read much later
as if they were current: the site inventory, the backup inventory and the
listing. Each has its own refresh policy, none says how old is too old, and
fields that depend on the clock are frozen when the file is written. A cache
that silently goes stale is worse than no cache when its content decides an
exit code, an alert or, later, a restore or an update.

## Decision

State on disk is one of three things, and each has its own rules.

- **Record:** the fact itself (a job's status, a slot's `meta.json`, the
  result of a backup run), written by whoever produces it. Nothing
  recomputes it.
- **Derived view:** rebuilt whole from records, such as the listing.
- **Cache:** the result of something expensive, or of something the reader
  is not allowed to compute. Only this kind needs a freshness contract.

For caches:

- Anything that depends on the current time is computed when reading, from
  facts stored with their timestamp.
- Each cache declares how old it may get; a reader reports the age of what it
  shows, and data past that limit is unknown, not good.
- A failed refresh keeps the last good value and records the failure.
- **Decisions read live.** Deleting, restoring, updating and rolling back
  never act on a cache; display, alerts and the UI may use one.
- Do not cache what is cheap to compute.

The mechanism (a small shared module, the file format, the migration of each
existing file) is tracked in
[#88](https://github.com/haztecaso/muelle/issues/88).

## Consequences

- A new file under the state directory has to say which of the three it is.
- Readers show how old a cache is, so the UI and the CLI cannot present stale
  data as current.
- Some documented JSON output (`muelle inventory`, `muelle backups`) changes
  shape; it is not one of the two public interfaces, and the change is
  recorded in the upgrade guide.
