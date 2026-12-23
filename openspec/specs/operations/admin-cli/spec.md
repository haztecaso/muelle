# admin-cli Specification

## Purpose

The admin CLI, `muelle`, lets the operator inspect and change a host without CI, and runs through the timers that do the routine work of pruning, refreshing the listing and refreshing inventories. The timers of backups and backup previews are specified with the backups and the backup previews.

## Requirements

### Requirement: The admin CLI runs as the muelle user with the host's configuration
The system SHALL install a `muelle` command on the host that always runs as the `muelle` user with the host's configuration: directly for that user, through a user switch for root, and through `sudo -u muelle` for any other user, who needs a sudo rule the operator grants.

#### Scenario: Operator as root
- **GIVEN** the operator is root
- **WHEN** they run `muelle status`
- **THEN** the command runs as `muelle`

#### Scenario: Account without a sudo rule
- **GIVEN** an account that may not run commands as `muelle`
- **WHEN** it runs `muelle status`
- **THEN** `sudo` refuses and nothing is read

### Requirement: Commands share the locks of the worker
The system SHALL take, for the commands that change a site's slots (`teardown`, `rm` and `prune`), the same per-site lock as the worker, and wait for it, so the CLI never races a deploy.

#### Scenario: Teardown during a deploy
- **GIVEN** a deploy of `site-a` is running
- **WHEN** the operator runs `muelle teardown site-a feature-x`
- **THEN** it waits until the deploy ends and then removes the previews

### Requirement: Errors are one line on stderr with exit status 1
The system SHALL print `muelle: <message>` on stderr and exit with status 1 when a command is refused (unknown site, invalid slot, no such slot, and so on), and SHALL exit with status 2 and a usage message when the arguments are malformed.

#### Scenario: Unknown site
- **GIVEN** a host with `site-a`
- **WHEN** the operator runs `muelle releases nope prod`
- **THEN** the output is `muelle: unknown site 'nope' (known: site-a)` and the status is 1

### Requirement: Site commands name only sites deployed from CI
The system SHALL accept as a site, in `status`, `releases`, `prune`, `teardown`, `rm` and `jobs`, only sites that receive deploys, and SHALL refuse others with a message that names their kind; `inventory` and `backups` accept the sites that have an inventory or a backup and refuse the others in the same way.

#### Scenario: WordPress site
- **GIVEN** the WordPress site `site-b` is not deployed from CI
- **WHEN** the operator runs `muelle status site-b`
- **THEN** the command is refused with "site 'site-b' (wordpress) is not deployed from CI"

### Requirement: status shows the slots of each site
The system SHALL show with `muelle status [site]`, for the given site or for every site deployed from CI, its production URL and a table of its slots with branch, current release, number of releases, deploy time and URL, or "nothing deployed".

#### Scenario: One site
- **GIVEN** `site-a` has `prod` and one preview
- **WHEN** the operator runs `muelle status site-a`
- **THEN** both slots are listed with the first 12 characters of their current release

### Requirement: releases lists the releases kept in a slot
The system SHALL list with `muelle releases <site> <slot>` the releases of `prod`, `next` or a preview, newest first by modification time, with `*` marking the current release and the time of each.

#### Scenario: Unknown slot
- **GIVEN** `site-a` has no `next`
- **WHEN** the operator runs `muelle releases site-a next`
- **THEN** it fails with "no slot 'next' for site 'site-a'"

#### Scenario: Invalid slot name
- **GIVEN** the argument `foo`
- **WHEN** it is neither `prod`, `next` nor a preview hash
- **THEN** the command is refused as an invalid slot

### Requirement: prune applies the retention rules now
The system SHALL apply, with `muelle prune [site]`, the retention rules of the environments and previews (previews past their lifetime, previews beyond the number kept, releases beyond the number kept per slot, never the current release), rebuild the listing and record the action as a job; and with `--no-record` SHALL do the same work without creating a job. The host SHALL run `muelle prune --no-record` once a day with a randomised delay of up to an hour, catching up after downtime.

#### Scenario: Lowered limit
- **GIVEN** the number of releases kept was lowered from 5 to 3
- **WHEN** the operator runs `muelle prune`
- **THEN** each slot keeps its current release and the newest others up to 3

#### Scenario: Timer run
- **GIVEN** a preview older than its site's lifetime and the daily timer fires
- **WHEN** it ends
- **THEN** the preview is removed and no new job appears in `muelle jobs`

### Requirement: teardown removes the previews of a branch
The system SHALL remove, with `muelle teardown <site> <branch>`, every preview of that branch, rebuild the listing and record the action as a job.

#### Scenario: Branch with two previews
- **GIVEN** two previews of `feature-x`
- **WHEN** the operator runs the command
- **THEN** both slots are gone and the listing no longer shows them

### Requirement: rm removes one next or preview slot, never prod
The system SHALL remove, with `muelle rm <site> <slot>`, the slot `next` or one preview with all its releases, SHALL refuse `prod` and a slot that does not exist before creating any job, and SHALL record a permitted removal as a job.

#### Scenario: Removing prod
- **GIVEN** the operator runs `muelle rm site-a prod`
- **WHEN** the command is executed
- **THEN** it is refused with "refusing to remove prod" and nothing changes

#### Scenario: Removing a preview
- **GIVEN** a deployed preview
- **WHEN** the operator removes its slot
- **THEN** it is no longer served and no longer listed

### Requirement: Host actions are recorded like CI requests
The system SHALL record `prune`, `teardown` and `rm` as a job with an identifier starting with `host-`, a status that ends as `success` or `failure`, and a log of the output, and SHALL rebuild the listing when the action succeeds.

#### Scenario: Failed action
- **GIVEN** `rm` fails while removing a slot
- **WHEN** it ends
- **THEN** its job is `failure`, the log holds the error, and the command exits with an error

### Requirement: index rebuilds the listing
The system SHALL rebuild the listing from the records of the jobs and the slots when the operator runs `muelle index`, and the host SHALL do it at every start of the receiver and every hour, with a delay of up to five minutes.

#### Scenario: Job of a killed worker
- **GIVEN** a job stayed `in_progress` for more than an hour
- **WHEN** the hourly rebuild runs
- **THEN** it leaves the listing

#### Scenario: Old failure
- **GIVEN** a failed job older than seven days
- **WHEN** the hourly rebuild runs
- **THEN** it is no longer in the listing

### Requirement: jobs shows recent jobs
The system SHALL show with `muelle jobs [site] [-n N]` the last 20 jobs by default, newest first, CI requests and host actions alike, one per line with update time, status, identifier, site, action, environment, branch and message.

#### Scenario: Limited
- **GIVEN** 50 jobs
- **WHEN** the operator runs `muelle jobs -n 5`
- **THEN** the five newest are shown

### Requirement: log prints the log of a job
The system SHALL print with `muelle log <id>` the full log of a job, including details that the public status hides, and SHALL refuse an identifier with characters other than letters, digits and hyphens or one with no log.

#### Scenario: No log
- **GIVEN** there is no log for `abc`
- **WHEN** the operator runs `muelle log abc`
- **THEN** it fails with "no log for 'abc'"

### Requirement: inventory shows what is deployed or installed
The system SHALL print with `muelle inventory [site]` one JSON document keyed by site name, reading static sites from the host each time and serving the other sites from a cache that it refreshes when missing or older than 26 hours; `--refresh` SHALL collect the inventories again regardless of age, drop the entries of sites that are gone when no site is named, and `--quiet` SHALL print nothing; the host SHALL run `muelle inventory --refresh --quiet` daily with a delay of up to an hour.

#### Scenario: Old cache
- **GIVEN** the cached inventory of `site-b` is 30 hours old
- **WHEN** the operator runs `muelle inventory site-b`
- **THEN** it is collected again before printing

#### Scenario: Collection fails
- **GIVEN** the helper of `site-b` is unreachable
- **WHEN** the operator runs `muelle inventory --refresh`
- **THEN** the last good inventory is printed with its error and the command exits with status 1

#### Scenario: Timer and a helper that is down
- **GIVEN** a site's helper does not answer
- **WHEN** the daily timer runs
- **THEN** the unit fails and the last good inventory stays

### Requirement: backups shows the backup inventory and signals problems by exit status
The system SHALL print with `muelle backups [site]` a JSON document with `sites` (per destination: archives, last archive, age, size and staleness; the last run; the cache block) and `destinations` (size and orphans of each repository), even when it exits with status 1, and SHALL exit with status 1, still printing it, if the inventory of a shown site is missing or older than 26 hours, a site is stale, or its last run failed, saying on stderr which site and a cause.

#### Scenario: Healthy
- **GIVEN** every site has a fresh inventory, a recent archive and a successful last run
- **WHEN** the operator runs `muelle backups`
- **THEN** the status is 0 and stderr is empty

#### Scenario: Site without backup
- **GIVEN** `site-a` is static
- **WHEN** the operator runs `muelle backups site-a`
- **THEN** it is refused with "has no backup"

#### Scenario: Repository error alone
- **GIVEN** only the size of a repository could not be refreshed
- **WHEN** the operator runs `muelle backups`
- **THEN** the status is 0

#### Scenario: Failed last run
- **GIVEN** the last run of `site-b` failed
- **WHEN** the operator runs `muelle backups`
- **THEN** stderr names `site-b` and the status is 1

### Requirement: preview commands drive backup previews on the executor
The system SHALL offer, when backup previews are enabled, `muelle preview start <site> [archive] [--destination D] [--ttl T]`, `stop <label>`, `extend <label> <ttl>` and `list`, each of which asks the executor and prints its JSON answer, and SHALL fail with a message when backup previews are not enabled.

#### Scenario: Start with defaults
- **GIVEN** backup previews are enabled and `site-b` has archives
- **WHEN** the operator runs `muelle preview start site-b`
- **THEN** the backup preview of the last archive known in the first destination by name starts and its URL is printed

#### Scenario: No archive known
- **GIVEN** the backup inventory knows no archive of `site-b` in the destination
- **WHEN** the operator runs `muelle preview start site-b` without an archive
- **THEN** it fails asking for an archive name

#### Scenario: Invalid duration
- **GIVEN** `--ttl soon`
- **WHEN** the command runs
- **THEN** it fails with "invalid duration"

### Requirement: certs creates a self-signed certificate pair
The system SHALL write with `muelle certs <name> [--host H]... [--dir D] [--days N]` a certificate `<name>.crt` and a key `<name>.key` (valid 3650 days by default, with the hosts in the subject alternative names, the key readable only by its owner), print their paths, and refuse to overwrite existing files.

#### Scenario: Without a muelle configuration
- **GIVEN** a machine with the muelle package and no muelle configuration
- **WHEN** the operator runs `muelle certs main`
- **THEN** the pair is created

#### Scenario: Existing pair
- **GIVEN** `main.crt` exists
- **WHEN** the command runs again
- **THEN** it fails and leaves both files as they were
