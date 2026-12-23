## MODIFIED Requirements

### Requirement: Archives are named by kind, site and time
The system SHALL name each archive `<kind>_<site>_<timestamp>` with a UTC time in the form `YYYYMMDDThhmmssZ`, the same name in every destination, taking the time once the run holds its locks, so that a run which waited for another is named after the moment it started working and not before.

#### Scenario: Name of an archive
- **GIVEN** the WordPress site `site-b` backed up at 03:00:00 UTC on 2026-12-10
- **WHEN** the backup completes
- **THEN** the archive is named `wordpress_site-b_20261210T030000Z`

#### Scenario: Site names that extend another
- **GIVEN** sites `site-b` and `site-b-2`
- **WHEN** archives are listed, pruned or counted for `site-b`
- **THEN** archives of `site-b-2` are never included

#### Scenario: A run that waited
- **GIVEN** a run of `site-b` that waited ten minutes for another run to end
- **WHEN** its archive is named
- **THEN** the time in the name is that of the end of the wait, not of the start of the run

### Requirement: Each site's last run is recorded
The system SHALL write, for each site after each attempt it records, a record with the start and end times, the result per destination (archive name, success, error, whether it was pruned and any prune error), the overall result, the error if any, the error of removing the dump if any, and, when maintenance mode was used, whether it was already active.

#### Scenario: Record of a failed run
- **GIVEN** a run in which a destination failed
- **WHEN** the operator runs `muelle backups`
- **THEN** the site's `last_run` shows `ok` false and the error of that destination

#### Scenario: A failed prune does not fail the backup
- **GIVEN** an archive was created and the prune that followed failed
- **WHEN** the run is recorded
- **THEN** the destination is successful and carries the prune error

### Requirement: Maintenance mode brackets the backup, and a site already in it is left as it is
The system SHALL put the site in maintenance mode through its site helper according to the site's mode: never for `off`, during the database dump for `dump` (the default), and until every destination has been written for `full`; and SHALL neither activate nor deactivate maintenance mode on a site that is already in it, SHALL still back it up and SHALL record that it was active.

#### Scenario: Mode dump
- **GIVEN** mode `dump`
- **WHEN** a site is backed up
- **THEN** maintenance mode is switched off again before the files are archived

#### Scenario: Mode full
- **GIVEN** mode `full`
- **WHEN** a site is backed up
- **THEN** maintenance mode stays on until every destination has been written, and the archives are pruned only after it is off

#### Scenario: Mode off
- **GIVEN** mode `off`
- **WHEN** a site is backed up
- **THEN** maintenance mode is never asked for

#### Scenario: Already in maintenance
- **GIVEN** a site in maintenance mode
- **WHEN** it is backed up
- **THEN** it is still in maintenance mode afterwards and its record says maintenance was active

### Requirement: Maintenance mode is switched off when a step fails
The system SHALL switch maintenance mode off again when the dump or the archiving fails, and SHALL report in the run's error if it could not. When it cannot switch it off after the dump in mode `dump`, it SHALL still archive the files and SHALL fail the run with that error.

#### Scenario: Dump fails
- **GIVEN** the database dump fails
- **WHEN** the run ends
- **THEN** the site is out of maintenance mode and the failure is recorded

#### Scenario: Switching off fails
- **GIVEN** the helper cannot switch maintenance mode off after the dump
- **WHEN** the run ends
- **THEN** the files are still archived, the run is recorded as failed and the error says maintenance mode may still be on

### Requirement: The database dump is taken as the site's own user and removal is requested after use
The system SHALL have the site helper dump the database as the site's user into the dump directory of that site, and SHALL ask the helper to remove the dump, and any partial dump, from it when the run of that site ends, whatever its result, and SHALL record a removal that failed in the run's record and fail the run.

#### Scenario: Dump leaves no copy behind
- **GIVEN** a completed backup
- **WHEN** the operator looks in the site's dump directory
- **THEN** `db.sql` is gone

#### Scenario: Dump that cannot be removed
- **GIVEN** the helper cannot remove `db.sql` after the archives were written
- **WHEN** the run ends
- **THEN** the record carries the error of the removal, `ok` is false and the run exits with status 1, while the archives stay

### Requirement: Concurrent runs on a destination wait for each other
The system SHALL serialise runs that touch the same destination with a lock taken before the archive is named and before maintenance mode is switched on, so a run waiting for another does not keep a site in maintenance mode. A run holds the locks of one site at a time, from its archive name to the end of its pruning.

#### Scenario: Two runs at once
- **GIVEN** a scheduled run in progress
- **WHEN** the operator starts a run of one site
- **THEN** that run waits and the site is not put in maintenance mode while it waits

#### Scenario: A run between two sites
- **GIVEN** a scheduled run that has finished `site-b` and not started `site-c`
- **WHEN** the operator starts a run of `site-c`
- **THEN** it may run before the scheduled run reaches `site-c`, and the scheduled run then waits for it

#### Scenario: Compaction and refresh
- **GIVEN** a run that has finished all its sites
- **WHEN** it compacts a destination and refreshes the inventory
- **THEN** each takes its own lock, apart from the locks of the sites

### Requirement: Retention is applied per site, only in destinations pruned by muelle
The system SHALL, once the archives of a site are written to every destination and its maintenance mode has ended, delete in each destination pruned by muelle (prune mode `host`, the default) the archives of that site the retention rules do not keep, and SHALL never prune or compact an `external` destination. Retention keeps, per site, every archive of the last day, 7 daily, 4 weekly and 12 monthly archives by default, each rule adjustable by the operator.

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

#### Scenario: Prune outside the outage
- **GIVEN** mode `full` and a host-pruned destination
- **WHEN** `site-b` is backed up
- **THEN** the deletes of the prune happen after maintenance mode is off

### Requirement: Space is reclaimed by compaction at most every few days
The system SHALL compact a destination it prunes at the end of the first run after a number of days since its last compaction (7 by default, 0 for every run), and only destinations pruned in that run, SHALL record the time of each compaction, and SHALL treat a record of the time that cannot be read as a destination never compacted, writing it again after the next compaction.

#### Scenario: Compacted recently
- **GIVEN** a destination was compacted two days ago and the period is 7 days
- **WHEN** a run ends
- **THEN** it is not compacted

#### Scenario: Compaction fails
- **GIVEN** compaction of a destination fails
- **WHEN** the run ends
- **THEN** the run exits with status 1 and the next run tries again

#### Scenario: Unreadable compaction time
- **GIVEN** the record of the last compaction of a destination holds something that is not a time
- **WHEN** a run ends
- **THEN** the destination is compacted, the run does not fail for that, and the record holds the new time

### Requirement: An unreadable destination is reported, not fatal
The system SHALL show a destination it cannot read with an `error` next to the facts of its last successful read in the inventory of a site, record its error in the run record, and keep serving the other destinations and sites; and when a refresh of the repository sizes or of the orphans fails, SHALL keep the previous ones and record the error and the time of the attempt next to the time of the last success.

#### Scenario: Destination down
- **GIVEN** `cloud` cannot be reached and was read successfully yesterday
- **WHEN** the inventory is refreshed
- **THEN** `muelle backups` shows an `error` for that destination together with the archive count, last archive and sizes of yesterday, treats it as stale, and still shows the other destinations

#### Scenario: Destination never read
- **GIVEN** `cloud` cannot be reached and was never read
- **WHEN** the inventory is refreshed
- **THEN** `muelle backups` shows an `error` for that destination and no facts

#### Scenario: Repository down at refresh
- **GIVEN** a cached repository size
- **WHEN** the next refresh fails
- **THEN** the size is still shown, with the error and the time of the attempt, and the age counted from the last success

### Requirement: The backup inventory is cached by the backup units and only read by the CLI
The system SHALL cache, per site and per destination, the facts the backup units read from the destinations (number of archives, last archive and its time, its sizes; the size of the repository, its deduplicated size and its orphans), after each site is backed up, at the end of each run once its compaction is done, and daily by a timer, and SHALL let `muelle backups` read only that cache and the run records, without contacting a destination or holding its secrets.

#### Scenario: After a backup
- **GIVEN** a backup of `site-b` completes
- **WHEN** `muelle backups site-b` runs
- **THEN** it shows the new archive without reading any destination

#### Scenario: Run of one site
- **GIVEN** a run of one site
- **WHEN** it ends
- **THEN** the repository sizes are refreshed too

#### Scenario: Sizes after compaction
- **GIVEN** a run that compacts a destination
- **WHEN** it ends
- **THEN** the size of that repository shown is the one after the compaction

#### Scenario: Orphans when the size cannot be read
- **GIVEN** a destination whose repository size cannot be read but whose archives can be listed
- **WHEN** the repositories are refreshed
- **THEN** its orphans are up to date and its size keeps the previous value with the error

#### Scenario: Destination offline
- **GIVEN** a destination is offline
- **WHEN** the operator runs `muelle backups` as the `muelle` user
- **THEN** the command answers immediately from the cache
