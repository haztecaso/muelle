# Files on the host

Where they live is described in
[Operating the host](../guides/operating.md#where-things-live). Times are UTC,
`YYYY-MM-DDTHH:MM:SSZ`.

## Status file

`<stateDir>/status/<id>.json`, served publicly as `/status/<id>`:

| field | content |
|---|---|
| `id` | job id |
| `state` | `queued`, `in_progress`, `success` or `failure` |
| `message` | human-readable progress or error (`internal error` for unexpected ones) |
| `url` | URL of the environment |
| `updated` | time of the last change |

## Job file

`<stateDir>/jobs/<id>.json`, not served. Host jobs carry only the fields that apply to them:

| field | content |
|---|---|
| `id` | job id (`host-...` for jobs started by the admin CLI) |
| `site` | site name (comma-separated for a CLI `prune` of several sites) |
| `action` | `deploy`, `teardown`, `announce`, `abort`, or the CLI's `prune`, `teardown`, `rm` |
| `env` | `prod`, `next` or `preview` |
| `branch` | branch of the request |
| `sha` | commit |
| `slot` | slot removed by `muelle rm` |
| `run_url` | GitHub Actions run, if the request carried one |
| `url` | URL of the environment |
| `created` | time the job was recorded |

## meta.json

`<baseDir>/<site>/<slot>/meta.json`, the last deploy of a slot:

| field | content |
|---|---|
| `site`, `env`, `branch`, `sha` | from the deploy request |
| `run_url` | run that deployed it (empty if none) |
| `deployed_at` | time of the deploy |

## index.json

`<stateDir>/index/index.json`, served as `/index.json` next to the listing:

- `generated`: time it was written.
- `entries`: deployed next and preview environments, each with `site, env,
  branch, sha, deployed_at, slot, url, repo, prod, run_url`.
- `jobs`: jobs shown in the listing (see
  [Which job is shown](../guides/listing.md#which-job-is-shown)), each with
  `id, site, action, env, branch, sha, url, run_url, state, message, updated,
  repo, prod`.

`repo` is the site's GitHub repository and `prod` its prod URL.

## Inventory

What `muelle inventory` prints. Every inventory has `site`, `kind` and
`generated_at`, then the kind's own fields. Static sites are read from disk
on each call. WordPress inventories are cached in
`<stateDir>/inventory/<site>.json` (not served; see [Caches](#caches)) and
carry a `cache` block; if the last refresh failed they also carry `error`,
next to the last good fields (or alone, if there never was one).

Static sites:

| field | content |
|---|---|
| `disk_bytes` | size of `<baseDir>/<site>` |
| `slots` | prod, next, then previews newest first: `slot`, `branch`, `sha`, `deployed_at`, `current` (release), `releases` (kept), `disk_bytes`, `files` (of the current release), and for previews `expires_at` (null without a TTL) |
| `previews` | number of preview slots |
| `last_job` | newest job of the site: `id`, `action`, `state`, `updated` (null if none) |

WordPress sites (each part may be `{"error": "..."}` instead):

| field | content |
|---|---|
| `core` | `version`, `updates` (from `wp core check-update`) |
| `plugins`, `themes` | `items`: `name`, `status`, `version`, `update`, `update_version` |
| `db` | `bytes` of the database |
| `disk` | `bytes` and `files` under `root` |
| `checksums` | `ok` and `output` of `wp core verify-checksums` |

## Backups

Under `<stateDir>/backups/`, written by the backup units (user
`muelle-backup`) and read by `muelle backups`:

| file | content |
|---|---|
| `<site>.run.json` | the last run: `site`, `kind`, `started`, `finished`, `ok`, `error`, `maintenance_was_active`, and per destination `ok`, `archive`, `error`, `prune_error` |
| `inventory/<site>.json` | cache of a site's archives: per destination `archives`, `last`, `last_time`, `size` (`original`, `compressed`, `deduplicated` bytes); a destination that cannot be read has `error` next to the facts of its last good read |
| `repositories/<destination>.json` | cache of a repository's size: `total_size`, `deduplicated_size` |
| `orphans/<destination>.json` | cache of a repository's orphans: `orphans` (refreshed apart from the size, so one failing keeps the other's numbers) |
| `locks/` | one lock per destination, and one per cache entry |

`muelle backups` adds to each site's facts what depends on the time of the
read: per destination `age_seconds` and `stale`, and for the site `stale`,
the `cache` block and `last_run` (read from `<site>.run.json`). Its
`destinations` are the cached repositories, each with its own `cache` block.

`/var/lib/muelle-backup-dumps/<site>/db.sql` holds a site's database dump only
while a backup runs (mode 0700, owned by the site's user).

## Caches

Files that hold the result of something expensive share one format and one
contract ([ADR 0002](../explanation/decisions/0002-derived-state.md)):

```json
{"version": 1, "generated_at": "…", "attempted_at": "…", "error": null, "data": {}}
```

`generated_at` is the last success, `attempted_at` the last attempt, and
`error` what the last attempt failed with: a failed refresh keeps the previous
`data`. A file of another `version`, or an unreadable one, reads as empty and
is rebuilt by the next refresh. Readers print the `cache` block:

| field | content |
|---|---|
| `generated_at`, `attempted_at` | as stored |
| `age_seconds` | now minus `generated_at`, computed when reading |
| `fresh` | there is a value and it is younger than the cache's maximum age (26 h for all of them) |
| `error` | the error of the last attempt, or null |

| cache | refreshed by | read by |
|---|---|---|
| `inventory/<site>.json` (WordPress) | `muelle-inventory.timer`, `muelle inventory --refresh`, a read of a missing or older one | `muelle inventory` |
| `backups/inventory/<site>.json` | `muelle-backup` after each site, `muelle-backups-inventory.timer` | `muelle backups` |
| `backups/repositories/<destination>.json` | the same, after every run | `muelle backups` |

The refreshes drop the entries of sites and destinations that no longer exist.
Nothing that deletes, restores or changes a site reads a cache.
