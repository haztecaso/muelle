## MODIFIED Requirements

### Requirement: Site helper limits are configurable
The system SHALL limit each helper request to `siteHelper.memoryMax` memory (default 512M), `siteHelper.cpuQuota` CPU (default 50%) and `siteHelper.timeoutSec` seconds (default 120), except the database dump of a site with backups, which may run `siteHelper.dumpTimeoutSec` seconds (default 3600), and SHALL serve at most `siteHelper.maxConnections` (default 4) requests at once per site. A request over its limit is stopped and the caller is told it timed out.

#### Scenario: Request outlives the timeout
- **GIVEN** `timeoutSec` is 120
- **WHEN** a helper request other than a dump runs longer
- **THEN** it is stopped, its partial files are removed and the caller sees that it timed out

#### Scenario: Slow dump
- **GIVEN** `timeoutSec` is 120 and a database whose dump takes ten minutes
- **WHEN** the site is backed up
- **THEN** the dump completes and is archived

#### Scenario: Dump outlives its limit
- **GIVEN** `dumpTimeoutSec` is 600 and a dump that takes longer
- **WHEN** the site is backed up
- **THEN** the dump is stopped, no partial `db.sql` or `db.sql.tmp` remains, and the run records the failure

#### Scenario: Operator raises the limits
- **GIVEN** the operator sets `siteHelper.timeoutSec = 600`
- **WHEN** the host is activated
- **THEN** each helper request may run for 600 seconds

## ADDED Requirements

### Requirement: Only the muelle-site group can reach a site helper
The system SHALL make each site helper socket readable and writable by root and the `muelle-site` group only (mode `0660`), a group that holds the `muelle` and `muelle-backup` users and nothing else of muelle, so that the socket's permissions are the only authorization and the compromise of the backup user does not reach the agent or the preview daemon.

#### Scenario: Another user
- **GIVEN** a user outside the `muelle-site` group
- **WHEN** it connects to the socket of a site helper
- **THEN** the connection is refused

#### Scenario: A muelle process
- **GIVEN** a process running as `muelle`
- **WHEN** it connects to the socket and sends a valid request
- **THEN** the helper answers

#### Scenario: The backup user
- **GIVEN** a process running as `muelle-backup`
- **WHEN** it connects to the socket and sends a valid request
- **THEN** the helper answers

## REMOVED Requirements

### Requirement: Only the muelle group can reach a site helper
**Reason**: The sockets of the site helpers get a group of their own, so that the backup user no longer needs the `muelle` group, which also reaches the agent and the preview daemon.
**Migration**: See "Only the muelle-site group can reach a site helper". Operators who put their own users in `muelle` to reach a site helper add them to `muelle-site`.
