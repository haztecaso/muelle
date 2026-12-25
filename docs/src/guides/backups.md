# Backups

> Backups cover WordPress sites. Static sites are not backed up: CI is their
> source of truth, and a release can be rebuilt and redeployed.

muelle takes one backup per site, atomic from the site's point of view: its
files and its database go into the same borg archive. Nothing happens
until you declare at least one destination, so upgrading changes nothing
for an existing host.

```nix
{
  services.muelle.backups = {
    schedule = "daily";   # OnCalendar of muelle-backup.timer (default)
    destinations = {
      nas = {
        repo = "ssh://backup@nas.example.com/./muelle";
        passphraseFile = "/run/secrets/borg-nas";    # read as root
        sshKeyFile = "/run/secrets/borg-nas-key";
        prune = "host";                              # default
      };
      offsite = {
        repo = "ssh://u123@u123.repo.example.com/./repo";
        passphraseFile = "/run/secrets/borg-offsite";
        sshKeyFile = "/run/secrets/borg-offsite-key";
        prune = "external";   # muelle never prunes it
      };
    };
    retention = { within = "1d"; daily = 7; weekly = 4; monthly = 12; };
    # staleAfterHours = 36;  # about 1.5 times the schedule's interval
  };

  # for every WordPress site (defaults shown)
  services.muelle.wordpress.backup.maintenanceMode = "dump";
}
```

You initialise the repositories yourself (`borg init`); every site shares
each one. A site is enabled by default
(`wordpress.sites.<name>.backup.enable`).

## What a backup is

One archive per site and destination, named
`<kind>_<site>_<timestamp>` (for instance `wordpress_blog_20261210T030000Z`),
holding:

- the site's `root`, minus the excludes, and
- the dump of its database, `/var/lib/muelle-backup-dumps/<site>/db.sql`.

To restore, extract both and import the dump with `wp db import`. Restores
and previews of backups arrive in later releases.

`muelle-backup.service` walks the sites one after another. A failure in one
site or one destination is recorded and the run goes on; the unit exits
with an error at the end if anything failed. Run one site by hand with
`systemctl start muelle-backup@<site>`. A lock per destination keeps two
runs apart. A `nixos-rebuild switch` or a deploy never restarts these units
(nor `muelle-inventory`, `muelle-prune` and `muelle-backups-inventory`): a run
in progress finishes with the version it started with, and the next one uses
the new one.

## Maintenance mode

`wordpress.backup.maintenanceMode` (kind) or
`wordpress.sites.<name>.backup.maintenanceMode` (site):

| mode | the site is in maintenance mode |
|---|---|
| `off` | never |
| `dump` (default) | while the database is dumped (seconds) |
| `full` | until the files are archived too: database and files agree with each other, at the cost of downtime for the whole archive |

A site that is already in maintenance mode is not touched (muelle neither
activates nor deactivates it) but is still backed up; the run records
`maintenance_was_active`.

If muelle cannot switch maintenance mode off again after the dump (mode
`dump`), it still archives the files; the run is recorded as failed and its
error says that maintenance mode may still be on, so the site needs a look.
Pruning always happens after maintenance mode is off.

## Excludes

`wordpress.backup.defaultExcludes` lists regenerable caches and other
backup plugins' archives. Their **contents** are left out; the directories
are archived, empty. Replace the list to change it; add to it with
`wordpress.backup.excludes` (every site) and
`wordpress.sites.<name>.backup.excludes` (one site). The three lists are
added together, with paths relative to the site's `root`.

`wp-content/uploads-webpc` (image copies made by the Converter for Media
plugin) is excluded by default: after a restore, regenerate it from the
plugin.

## Pruning

`prune = "host"` (default): after each backup muelle prunes the site's
archives in that destination with `retention`. Pruning only marks space as
free; `borg compact` returns it, and it is the costliest operation on a
remote repository, so muelle compacts once at the end of a run, and only if
`compactEveryDays` (7 by default, 0: after every run) have passed since the
last time. A failed backup is not pruned, so a site that fails for weeks
keeps its old archives until it succeeds again.

`prune = "external"`: muelle never prunes or compacts it; use an append-only
key and prune from a trusted machine, so a compromised web host cannot delete
its own backups (see the [host contract](../explanation/host-contract.md#backups)).

### Pruning an external destination

The repository is shared by every site and `retention` is per site, so
**always** pass `-a` with the site's glob. Without it, `borg prune` applies
the retention to the whole repository: `--keep-daily 7` keeps seven daily
archives in total, and deletes the rest of every site.

```sh
# one command per site, with the same retention as the host would use
borg prune -a 'wordpress_blog_[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]T[0-9][0-9][0-9][0-9][0-9][0-9]Z' \
  --keep-within 1d --keep-daily 7 --keep-weekly 4 --keep-monthly 12 "$REPO"
borg compact "$REPO"   # separate step, from the full-access key
```

The glob spells out the timestamp so that `wordpress_blog_*` cannot match the
archives of a site named `blog-2`. Check `muelle backups` for the names
(`last` of each destination). With borg 1.x, look at the repository's
transaction log before the first prune after an append-only session (see the
host contract).

## Removed sites (orphans)

Retention only reaches the sites muelle backs up. When a site is removed from
the configuration (or its `backup.enable` is turned off), its archives stay
in the repository. `muelle backups` lists them in
`destinations.<name>.orphans`, by `<kind>_<site>`, with the number of
archives and the last one (refreshed daily and after `muelle-backup
orphan`, with its own age in `destinations.<name>.orphans_cache`). Names that are not exactly `<kind>_<site>_<timestamp>` are never
reported. Nothing deletes them on its own: when you do not need them any
more,

```sh
systemctl start muelle-backup-orphan@wordpress_blog
```

deletes the archives of `wordpress_blog` in every destination pruned by the
host and compacts it. Destinations with `prune = "external"` are not touched:
delete there from a trusted machine with `borg delete -a <glob>`.

## The inventory

```sh
muelle backups           # every site, as JSON
muelle backups blog
```

reads what the backup units cached: per destination, the number of
archives, the last one, its age and size, and the last run. The age and
`stale` are computed when you run it, from the time of the last archive, so
they never lag behind the cache. It exits with 1 when

- a site has no backup, or the last one is older than `staleAfterHours`
  (36 by default, about 1.5 times a daily schedule: raise it if you back up
  less often);
- the inventory is missing or older than 26 hours: if
  `muelle-backups-inventory.timer` stops firing, backups that stopped cannot
  go unnoticed;
- the last run failed (a failed run shows in `last_run` until the next one
  succeeds),

so a plain check of the exit code is enough to alert. The cache is refreshed
after every backup and daily by `muelle-backups-inventory.timer`; `muelle`
itself never holds the repository secrets. The `destinations` of the output
are the repositories (size and orphaned archives), refreshed with it; each
has a `cache` block with the age of those numbers.

## Looking at a backup

[Backup previews](backup-previews.md) (experimental) serve a temporary copy of a site as of one of
its archives, to look at it before restoring.

## Next to your own backups

muelle backs the sites up through its own user and does not touch other
backup jobs on the host. Keep them while you validate muelle's: compare
`muelle backups` with your repositories and do a test restore, then retire
the coarse whole-host jobs and, with them,
`services.muelle.wordpress.registerMysqlBackup`.
