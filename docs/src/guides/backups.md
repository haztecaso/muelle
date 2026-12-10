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
- the dump of its database, `/var/lib/muelle-backup-spool/<site>/db.sql`.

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
archives in that destination with `retention`, then compacts. `prune =
"external"`: muelle never prunes it; use an append-only key and prune from
a trusted machine, so a compromised web host cannot delete its own backups
(see the [host contract](../explanation/host-contract.md#backups)).

## The inventory

```sh
muelle backups           # every site, as JSON
muelle backups blog
```

reads what the backup units cached: per destination, the number of
archives, the last one, its age and size, and the last run. It exits with 1
when a site has no backup, the last one is older than `staleAfterHours`
(36 by default, about 1.5 times a daily schedule: raise it if you back up
less often) or the last run failed (a failed run shows in `last_run` until the
next one succeeds), so a plain check of the exit code is enough to alert. The cache is refreshed after every backup and daily by
`muelle-backups-inventory.timer`; `muelle` itself never holds the
repository secrets.

## Next to your own backups

muelle backs the sites up through its own user and does not touch other
backup jobs on the host. Keep them while you validate muelle's: compare
`muelle backups` with your repositories and do a test restore, then retire
the coarse whole-host jobs and, with them,
`services.muelle.wordpress.registerMysqlBackup`.
