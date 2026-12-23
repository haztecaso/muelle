# site-backups Specification

## Purpose

muelle backs up the WordPress sites of a host to one or more destinations, keeps them according to a retention policy, and reports what each destination holds. Static sites are not backed up: CI is their source of truth.

## Requirements

### Requirement: Backups are off until a destination is declared
The system SHALL make no backups and run no backup unit unless the operator declares at least one destination.

#### Scenario: No destination
- **GIVEN** a host with WordPress sites and no destination
- **WHEN** the host is switched to its configuration
- **THEN** no backup timer or backup unit exists and no site has a backup

#### Scenario: Destination but nothing to back up
- **GIVEN** a destination is declared and no site has the backup capability
- **WHEN** the configuration is evaluated
- **THEN** it is refused unless the host only runs backup previews as an executor

### Requirement: Only WordPress sites with the backup capability are backed up
The system SHALL back up a site only if it is a WordPress site with the backup capability, which every WordPress site has when a destination is declared and the operator has not turned it off for that site.

#### Scenario: Static site
- **GIVEN** a static site `site-a`
- **WHEN** the operator runs `muelle backups site-a`
- **THEN** it is refused with `site 'site-a' (static) has no backup`

#### Scenario: Backup turned off for one site
- **GIVEN** a WordPress site with its backup turned off
- **WHEN** a backup run happens
- **THEN** the site is skipped

### Requirement: A backup is one archive per site and destination
The system SHALL store each backup as one archive per destination holding the site's root, minus the excludes, and the database dump taken for that backup. Files and database are from the same moment only in maintenance mode `full`.

#### Scenario: Both parts in the same archive
- **GIVEN** a backed-up site `site-b`
- **WHEN** a backup completes
- **THEN** every destination holds an archive with the site's files and its `db.sql`

### Requirement: Archives are named by kind, site and time
The system SHALL name each archive `<kind>_<site>_<timestamp>` with a UTC time in the form `YYYYMMDDThhmmssZ`, the same name in every destination.

#### Scenario: Name of an archive
- **GIVEN** the WordPress site `site-b` backed up at 03:00:00 UTC on 2026-12-10
- **WHEN** the backup completes
- **THEN** the archive is named `wordpress_site-b_20261210T030000Z`

#### Scenario: Site names that extend another
- **GIVEN** sites `site-b` and `site-b-2`
- **WHEN** archives are listed, pruned or counted for `site-b`
- **THEN** archives of `site-b-2` are never included

### Requirement: Backup runs are scheduled or started per site
The system SHALL run one backup run daily by default, at a schedule the operator can set, with a randomised delay of up to an hour, that backs up every site with a backup one after another in alphabetical order, and SHALL let the operator start a run of a single site at any time through a per-site unit.

#### Scenario: Several sites
- **GIVEN** sites `site-b` and `site-c`
- **WHEN** the timer fires
- **THEN** `site-b` is backed up completely before `site-c` starts

#### Scenario: Missed run
- **GIVEN** the host was off at the scheduled time
- **WHEN** it is next up
- **THEN** the run starts

#### Scenario: Switch during a backup
- **GIVEN** a backup run is in progress
- **WHEN** the operator switches the host to a new configuration
- **THEN** the run finishes and the next one uses the new configuration

#### Scenario: Site without backup
- **GIVEN** a site that is not backed up
- **WHEN** a run of that site is started
- **THEN** it fails at once with "has no backup" and exit status 1

### Requirement: A failure is recorded and the run goes on
The system SHALL record the failure of a destination, or of a site whose helper cannot do its part, and continue with the other sites and destinations, and SHALL end the run with exit status 1 if anything failed.

#### Scenario: One destination fails
- **GIVEN** a site with destinations `nas` and `cloud` and the second unreachable
- **WHEN** the site is backed up
- **THEN** the first destination holds the new archive, the record names the error of the second, and the run exits with status 1

#### Scenario: One site fails
- **GIVEN** the helper of `site-b` is unreachable
- **WHEN** a run happens
- **THEN** `site-c` is still backed up and the run exits with status 1

### Requirement: Each site's last run is recorded
The system SHALL write, for each site after each attempt it records, a record with the start and end times, the result per destination (archive name, success, error, whether it was pruned and any prune error), the overall result, the error if any, and, when maintenance mode was used, whether it was already active.

#### Scenario: Record of a failed run
- **GIVEN** a run in which a destination failed
- **WHEN** the operator runs `muelle backups`
- **THEN** the site's `last_run` shows `ok` false and the error of that destination

#### Scenario: A failed prune does not fail the backup
- **GIVEN** an archive was created and the prune that followed failed
- **WHEN** the run is recorded
- **THEN** the destination is successful and carries the prune error

### Requirement: Maintenance mode brackets the backup, and a site already in it is left as it is
The system SHALL put the site in maintenance mode through its site helper according to the site's mode: never for `off`, during the database dump for `dump` (the default), and until every destination has been written and pruned for `full`; and SHALL neither activate nor deactivate maintenance mode on a site that is already in it, SHALL still back it up and SHALL record that it was active.

#### Scenario: Mode dump
- **GIVEN** mode `dump`
- **WHEN** a site is backed up
- **THEN** maintenance mode is switched off again before the files are archived

#### Scenario: Mode full
- **GIVEN** mode `full`
- **WHEN** a site is backed up
- **THEN** maintenance mode stays on until every destination has been written and pruned

#### Scenario: Mode off
- **GIVEN** mode `off`
- **WHEN** a site is backed up
- **THEN** maintenance mode is never asked for

#### Scenario: Already in maintenance
- **GIVEN** a site in maintenance mode
- **WHEN** it is backed up
- **THEN** it is still in maintenance mode afterwards and its record says maintenance was active

### Requirement: Maintenance mode is switched off when a step fails
The system SHALL switch maintenance mode off again when the dump or the archiving fails, and SHALL report in the run's error if it could not.

#### Scenario: Dump fails
- **GIVEN** the database dump fails
- **WHEN** the run ends
- **THEN** the site is out of maintenance mode and the failure is recorded

#### Scenario: Switching off fails
- **GIVEN** the helper cannot switch maintenance mode off
- **WHEN** the run ends
- **THEN** the error says maintenance mode may still be on

### Requirement: The database dump is taken as the site's own user and removal is requested after use
The system SHALL have the site helper dump the database as the site's user into the dump directory of that site, and SHALL ask the helper to remove the dump from it when the run of that site ends, whatever its result.

#### Scenario: Dump leaves no copy behind
- **GIVEN** a completed backup
- **WHEN** the operator looks in the site's dump directory
- **THEN** `db.sql` is gone

### Requirement: Excludes leave out contents, not directories
The system SHALL leave out the contents of the excluded paths, relative to the site's root, while archiving the directories themselves empty. The excluded paths are the kind's defaults (regenerable caches and other backup plugins' archives, replaceable by the operator) plus the paths added for every site and those added for the site.

#### Scenario: Cache directory
- **GIVEN** `wp-content/cache` is excluded
- **WHEN** a site is backed up
- **THEN** the archive holds `wp-content/cache` as an empty directory

### Requirement: A site is backed up to every destination with that destination's credentials
The system SHALL write each backup to every destination declared by the operator, all destinations shared by every site, using the passphrase and the SSH key the operator names for each destination, handed to the backup unit as credentials, and SHALL use a destination without a passphrase as an unencrypted one that was declared so.

#### Scenario: Two destinations
- **GIVEN** destinations `nas` and `cloud`
- **WHEN** `site-b` is backed up
- **THEN** both hold an archive with the same name

#### Scenario: Unencrypted destination
- **GIVEN** a destination with no passphrase file
- **WHEN** a backup runs
- **THEN** it is used without a prompt

### Requirement: Concurrent runs on a destination wait for each other
The system SHALL serialise runs that touch the same destination with a lock taken before maintenance mode is switched on, so a run waiting for another does not keep a site in maintenance mode.

#### Scenario: Two runs at once
- **GIVEN** a scheduled run in progress
- **WHEN** the operator starts a run of one site
- **THEN** that run waits and the site is not put in maintenance mode while it waits

### Requirement: Retention is applied per site, only in destinations pruned by muelle
The system SHALL, after each successful archive in a destination whose prune mode is `host` (the default), delete the archives of that site that the retention rules do not keep, and SHALL never prune or compact a destination whose prune mode is `external`. Retention keeps, per site, every archive of the last day, 7 daily, 4 weekly and 12 monthly archives by default, each rule adjustable by the operator.

#### Scenario: Host-pruned destination
- **GIVEN** retention of 7 daily, 4 weekly and 12 monthly archives
- **WHEN** `site-b` is backed up
- **THEN** its older archives beyond those rules are deleted from the destination

#### Scenario: External destination
- **GIVEN** a destination marked `external`
- **WHEN** backups run
- **THEN** archives are only added to it

#### Scenario: Shared destination
- **GIVEN** sites `site-b` and `site-c` share a destination
- **WHEN** `site-b` is pruned
- **THEN** archives of `site-c` are untouched

#### Scenario: Rule left out
- **GIVEN** the yearly rule is zero
- **WHEN** a prune runs
- **THEN** no archive is kept for being the last of a year

#### Scenario: Retention that keeps nothing
- **GIVEN** every retention rule is zero or unset
- **WHEN** a prune is attempted
- **THEN** it is refused and no archive is deleted

#### Scenario: Site failing for weeks
- **GIVEN** backups of `site-b` to a destination keep failing
- **WHEN** runs happen
- **THEN** its older archives there are kept

### Requirement: Space is reclaimed by compaction at most every few days
The system SHALL compact a destination it prunes at the end of the first run after a number of days since its last compaction (7 by default, 0 for every run), and only destinations pruned in that run, and SHALL record the time of each compaction.

#### Scenario: Compacted recently
- **GIVEN** a destination was compacted two days ago and the period is 7 days
- **WHEN** a run ends
- **THEN** it is not compacted

#### Scenario: Compaction fails
- **GIVEN** compaction of a destination fails
- **WHEN** the run ends
- **THEN** the run exits with status 1 and the next run tries again

### Requirement: Archives of sites without a backup are reported as orphans and never deleted unasked
The system SHALL report as orphans the archives named like muelle's (`<kind>_<site>_<timestamp>`) whose site has no backup on the host, grouped by `<kind>_<site>` with their number and the last one, under their destination in `muelle backups` as of the last repository refresh, and SHALL NOT prune or delete them on its own. Names that do not match exactly are never reported.

#### Scenario: Site removed
- **GIVEN** `site-d` was removed from the configuration
- **WHEN** the repositories are next refreshed and read
- **THEN** `wordpress_site-d` appears as an orphan with its archive count

#### Scenario: Foreign archive
- **GIVEN** an archive named `manual-copy`
- **WHEN** orphans are computed
- **THEN** it is not reported

### Requirement: The operator can delete the archives of an orphan
The system SHALL delete the archives of one orphan, named `<kind>_<site>`, in every destination pruned by muelle when the operator starts the per-orphan unit, compact each destination it deleted from, refresh the inventory, and leave `external` destinations untouched.

#### Scenario: Deleting an orphan
- **GIVEN** `wordpress_site-d` is an orphan
- **WHEN** the operator starts the orphan unit for it
- **THEN** its archives are gone from each host-pruned destination and the inventory is refreshed

#### Scenario: A configured site
- **GIVEN** `wordpress_site-b` belongs to a backed-up site
- **WHEN** the unit is started for it
- **THEN** it reports that there are no orphan archives, deletes nothing and fails with exit status 1

#### Scenario: External destination
- **GIVEN** a destination marked `external`
- **WHEN** the unit runs
- **THEN** it reports that prune is external and leaves it alone

### Requirement: An unreadable destination is reported, not fatal
The system SHALL show a destination it cannot read with an `error` in place of its facts in the inventory of a site, record its error in the run record, and keep serving the other destinations and sites; and when a refresh of the repository sizes fails, SHALL keep the previous sizes and record the error and the time of the attempt next to the time of the last success.

#### Scenario: Destination down
- **GIVEN** `cloud` cannot be reached
- **WHEN** the inventory is refreshed
- **THEN** `muelle backups` shows an `error` for that destination, treats it as stale, and still shows the other destinations

#### Scenario: Repository down at refresh
- **GIVEN** a cached repository size
- **WHEN** the next refresh fails
- **THEN** the size is still shown, with the error and the time of the attempt, and the age counted from the last success

### Requirement: The backup inventory is cached by the backup units and only read by the CLI
The system SHALL cache, per site and per destination, the facts the backup units read from the destinations (number of archives, last archive and its time, its sizes; the size of the repository, its deduplicated size and its orphans), after each site is backed up, at the end of each run and daily by a timer, and SHALL let `muelle backups` read only that cache and the run records, without contacting a destination or holding its secrets.

#### Scenario: After a backup
- **GIVEN** a backup of `site-b` completes
- **WHEN** `muelle backups site-b` runs
- **THEN** it shows the new archive without reading any destination

#### Scenario: Run of one site
- **GIVEN** a run of one site
- **WHEN** it ends
- **THEN** the repository sizes are refreshed too

#### Scenario: Destination offline
- **GIVEN** a destination is offline
- **WHEN** the operator runs `muelle backups` as the `muelle` user
- **THEN** the command answers immediately from the cache

### Requirement: Age, staleness and the last run are computed when read
The system SHALL compute, when the inventory is read, the age of the last archive from the time in its name and whether the destination is stale (no archive, a last archive older than the stale threshold, 36 hours by default, or an error), SHALL treat a site's inventory that is missing or older than 26 hours as not fresh and its site as stale, and SHALL read the last run from its run record.

#### Scenario: Time passes with no refresh
- **GIVEN** a cached inventory 20 hours old whose last archive was already 26 hours old when it was cached
- **WHEN** it is read
- **THEN** the age is 46 hours and the destination is stale

#### Scenario: Timer stopped
- **GIVEN** the inventory timer stopped firing 30 hours ago
- **WHEN** `muelle backups` runs
- **THEN** the cache block says `fresh` false and the site is stale

#### Scenario: Last run failed, archive recent
- **GIVEN** the last run failed after an archive made 2 hours ago
- **WHEN** `muelle backups` runs
- **THEN** the site is not stale, `last_run.ok` is false and the exit status is 1

### Requirement: The inventory forgets what no longer exists
The system SHALL drop from the cache, when the daily refresh runs, the entries of sites that are no longer backed up and of destinations that are no longer declared.

#### Scenario: Destination removed
- **GIVEN** `cloud` was removed from the configuration
- **WHEN** the daily refresh runs
- **THEN** it no longer appears in `muelle backups`

### Requirement: Decisions read the destination, never the cache
The system SHALL read the destination itself, not the inventory, before it deletes an archive, so a stale or missing cache cannot change what is deleted.

#### Scenario: Stale cache before an orphan delete
- **GIVEN** the cache lists no orphan for `wordpress_site-d`
- **WHEN** the orphan unit runs for it and the destination holds its archives
- **THEN** the archives are found by reading the destination and deleted
