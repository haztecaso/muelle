## MODIFIED Requirements

### Requirement: A backup preview never changes the site or the archive
The system SHALL leave the live site, its database and the archive untouched by whatever is done in a backup preview, SHALL mount the archive read-only, and SHALL let the backup preview write to its own copy of the site's files, its own copy of the database and its sessions, keeping those changes only until the backup preview ends.

#### Scenario: Saving in the admin
- **GIVEN** a backup preview
- **WHEN** a user saves a setting in its admin
- **THEN** it shows in the backup preview and the live site does not change, and after the backup preview is stopped starting it again shows the original setting

#### Scenario: Writing into the archive
- **GIVEN** a running backup preview
- **WHEN** something tries to create a file in the mounted archive
- **THEN** it fails

#### Scenario: Uploading a file
- **GIVEN** a running backup preview
- **WHEN** the site's PHP creates `wp-content/uploads/x` in the backup preview
- **THEN** the file is served by the backup preview, the live site does not have it, and after the backup preview is stopped starting it again does not have it either

### Requirement: A backup preview has a URL fixed by the archive
The system SHALL serve a backup preview at `<site>-<six hex digits>.<host domain>`, the digits derived from the archive's name, so that the same archive always has the same URL and starting it again returns the running one without a new start. A record whose services are no longer running is not a running backup preview: starting it again starts it anew.

#### Scenario: Starting twice
- **GIVEN** a running backup preview of one archive
- **WHEN** the operator starts it again
- **THEN** the same label and URL come back, marked as existing, and its expiry is unchanged

#### Scenario: Site name too long
- **GIVEN** a site whose name would make the label longer than 63 characters
- **WHEN** a start is requested
- **THEN** it is refused saying the name is too long for a host name

#### Scenario: Services gone
- **GIVEN** a backup preview whose services were stopped by hand or by a reboot while its record remains
- **WHEN** the operator starts it again
- **THEN** it starts anew and the answer is not marked as existing

### Requirement: Backup previews are marked and rewritten for their URL
The system SHALL add to every HTML page of a backup preview a small banner naming the site, the archive and the time left, rewrite the site's own address to the preview's host in HTML, CSS, JavaScript and JSON, hide the site's content security policy, never pass on to the visitor the header the executor uses to name the site's own address, and send `noindex, nofollow` and `no-store`.

#### Scenario: Page of a backup preview
- **GIVEN** a backup preview of `blog.test`
- **WHEN** a visitor loads a page
- **THEN** the page includes the banner script, its links point to the preview's host and not to `blog.test`, and the response forbids indexing and caching

#### Scenario: Facts for the banner
- **GIVEN** a running backup preview
- **WHEN** its `/__muelle/preview.json` is requested
- **THEN** it returns the site, the archive name, the creation time and the expiry

#### Scenario: Internal header
- **GIVEN** a running backup preview of `blog.test`
- **WHEN** a visitor loads a page
- **THEN** the response has no `X-Muelle-Origin` header and the links still point to the preview's host

### Requirement: A backup preview has a lifetime
The system SHALL give a backup preview a lifetime of 60 seconds up to the executor's maximum (24 hours unless changed) counted from its start, the host's default (one hour unless changed) when none is given, accepting durations such as `90m` or `2h` (a bare number is seconds), and SHALL refuse a lifetime outside that range. `muelle preview extend` SHALL move the expiry to the given duration from now, never earlier and never past the maximum from the start, and update the banner.

#### Scenario: Default lifetime
- **GIVEN** no lifetime on the command line
- **WHEN** a backup preview starts
- **THEN** it expires one hour later

#### Scenario: Too long
- **GIVEN** a lifetime over the maximum
- **WHEN** the operator starts or extends a backup preview
- **THEN** it is refused with the allowed range

#### Scenario: Extend
- **GIVEN** a backup preview with ten minutes left
- **WHEN** the operator extends it by `1h`
- **THEN** its expiry is one hour from now

#### Scenario: Extend by less than what is left
- **GIVEN** a backup preview with two hours left
- **WHEN** the operator extends it by `10m`
- **THEN** its expiry does not change

#### Scenario: Extend past the maximum
- **GIVEN** a maximum of 24 hours and a backup preview started 20 hours ago
- **WHEN** the operator extends it by `24h`
- **THEN** its expiry is four hours from now, 24 hours after its start

#### Scenario: Unknown label
- **GIVEN** no running backup preview with the label
- **WHEN** the operator extends it
- **THEN** it fails saying there is no running backup preview of that label

### Requirement: A backup preview ends when stopped or expired
The system SHALL stop a backup preview on request and, within about a minute, end every one whose time is up, whose services stopped or whose start did not finish in 15 minutes, removing everything it created (mounts, writable layer, database) so that its URL stops serving. It SHALL also remove the leftovers of crashed or failed starts that no record accounts for, never those of a start in progress. Stopping a label with nothing to remove succeeds and says `stopped: false`.

#### Scenario: Stop
- **GIVEN** a running backup preview
- **WHEN** the operator stops it
- **THEN** its URL no longer serves it, nothing of it remains on the executor and `muelle preview list` omits it

#### Scenario: Stop of an unknown label
- **GIVEN** no backup preview and no leftovers with the label
- **WHEN** the operator stops it
- **THEN** the answer says `stopped` is false and nothing changes

#### Scenario: Expiry
- **GIVEN** a backup preview started with 60 seconds
- **WHEN** the time is up and the minutely check has run
- **THEN** it is gone like a stopped one

#### Scenario: Leftover
- **GIVEN** a failed start left a mount or directory with no record
- **WHEN** the check runs
- **THEN** it is removed

#### Scenario: Services gone
- **GIVEN** a backup preview whose services were stopped by hand or by a reboot
- **WHEN** the check runs
- **THEN** its record, writable layer and database are removed, and it no longer counts against the maximum number

#### Scenario: Crashed start
- **GIVEN** a start that was killed and left a record in the state `starting`, 20 minutes old
- **WHEN** the check runs
- **THEN** it is removed, and the same backup preview can be started again

#### Scenario: Start in progress
- **GIVEN** a start that has written its record and directories but not started its services
- **WHEN** the check runs at that moment
- **THEN** nothing of it is removed and the start succeeds

### Requirement: Backup previews are listed
The system SHALL list the backup previews of the executor that have a record and are running or starting as JSON with, for each, its label, site, archive name, destination, public and origin hosts, state, creation and expiry times, the seconds remaining and whether it expired, computed at the moment of reading.

#### Scenario: List
- **GIVEN** one backup preview with 40 minutes left
- **WHEN** the operator runs `muelle preview list`
- **THEN** its entry shows 2400 seconds remaining and not expired

#### Scenario: Record without services
- **GIVEN** a record whose services are no longer running
- **WHEN** the operator runs `muelle preview list`
- **THEN** it is not listed

### Requirement: A start is refused when it is not allowed
The system SHALL refuse to start a backup preview, creating nothing and saying why, when the executor already runs the maximum number (3 unless changed), when the site is not a WordPress site with backups or has no domain, when the archive is not a WordPress archive of that very site, when the site's name cannot be part of a host name, when the destination is not one the host has, when the label equals that of a running backup preview of another archive, or when the same one is still starting.

#### Scenario: Limit reached
- **GIVEN** the maximum number running
- **WHEN** the operator starts a backup preview of another archive
- **THEN** it is refused saying that one must be stopped first

#### Scenario: Static site
- **GIVEN** a static site
- **WHEN** the operator starts a backup preview of it
- **THEN** it is refused saying the site has no WordPress backup to preview

#### Scenario: Archive of another site
- **GIVEN** site `blog` and the name of an archive of site `shop`
- **WHEN** the operator starts it for `blog`
- **THEN** it is refused as not a WordPress archive of that site

#### Scenario: Site name that is not a host name
- **GIVEN** a site named `blog--old`, whose name cannot be part of a host name
- **WHEN** the operator starts a backup preview of one of its archives
- **THEN** it is refused saying the site name cannot be used in a host name, not that the archive is of another site

#### Scenario: Unknown destination
- **GIVEN** a destination that is not configured
- **WHEN** a start names it
- **THEN** it is refused listing the known ones

#### Scenario: Label clash
- **GIVEN** a running backup preview of one archive and another archive of the same site with the same six digits
- **WHEN** the operator starts the second
- **THEN** it is refused saying the other one must be stopped first

### Requirement: The transport to an executor is authenticated
The system SHALL accept jobs over the network only from the one client certificate the agent pins, presented by a client that itself accepts only the agent's pinned certificate, SHALL serve backup previews to the main host over mutual TLS with pinned certificates, whatever the transport of the jobs, and SHALL use plain HTTP for the jobs only when the operator switched on insecure transport.

#### Scenario: Wrong or no client certificate
- **GIVEN** a client without the pinned certificate
- **WHEN** it connects to the agent
- **THEN** the connection is refused

#### Scenario: Wrong server certificate
- **GIVEN** a main host that pins a different agent certificate
- **WHEN** it submits a job
- **THEN** the executor reports that it cannot reach the agent

#### Scenario: Missing certificates
- **GIVEN** an agent that listens on an address and has no certificates and no insecure transport
- **WHEN** the operator evaluates the host configuration
- **THEN** it fails

#### Scenario: Insecure jobs, secure previews
- **GIVEN** backup previews on an executor with an address, insecure transport and no certificates
- **WHEN** the operator evaluates the host configuration
- **THEN** it fails saying the previews' data plane needs the certificates

### Requirement: Jobs can be followed and failures are visible
The system SHALL keep a record and a log of every job that the executor can be asked for for seven days, report the executor's refusal or failure message to the operator with the log, and, for jobs left unfinished by an agent restart, record a start whose backup preview is already running as succeeded and every other as failed with that reason, without stopping backup previews that already run.

#### Scenario: Agent restart
- **GIVEN** a start still in progress
- **WHEN** the agent restarts and the backup preview did not come up
- **THEN** the job is recorded as failed with `agent restarted`, and backup previews that were already running keep running

#### Scenario: Agent restart after the start went through
- **GIVEN** a start in progress whose backup preview became ready while the agent was restarting
- **WHEN** the agent is up again
- **THEN** the job is recorded as succeeded with the backup preview as its result

#### Scenario: Old jobs
- **GIVEN** a job that ended eight days ago
- **WHEN** the host cleans its temporary files
- **THEN** its record and log are deleted, and a job older than the allowed skew can no longer be replayed

## ADDED Requirements

### Requirement: The default lifetime is within the allowed range
The system SHALL refuse a configuration whose default lifetime of backup previews is below 60 seconds or above its maximum.

#### Scenario: Default beyond the maximum
- **GIVEN** a default lifetime of 2 days and a maximum of 1 day, or a default of 30 seconds
- **WHEN** the operator evaluates the host configuration
- **THEN** it fails saying the default must be between 60 seconds and the maximum

### Requirement: Services of a backup preview are confined and isolated from each other
The system SHALL run the database, import, PHP and web services of a backup preview as that backup preview's own preview user, with no capabilities, a restricted filesystem view and a memory limit each, and SHALL run the services that mount the archive and the overlay with a memory limit, without network where every destination is a local path, and with only the capabilities mounting needs, so that one backup preview cannot read the files, database or sockets of another.

#### Scenario: Different users
- **GIVEN** two running backup previews on one executor
- **WHEN** their services are inspected
- **THEN** each runs as its own unprivileged preview user and the two users differ

#### Scenario: Reading another backup preview
- **GIVEN** two running backup previews on one executor
- **WHEN** the PHP of one tries to read the database socket or the files of the other
- **THEN** it is refused

#### Scenario: Mount services
- **GIVEN** a running backup preview
- **WHEN** the services that mount its archive and its overlay are inspected
- **THEN** each has a memory limit, and the overlay service has no network

### Requirement: Short actions are not queued behind starts
The system SHALL answer the stop, extend and list of backup previews while starts, which may take minutes, are in progress, even when as many starts as the executor allows are running.

#### Scenario: Stop during starts
- **GIVEN** the maximum number of backup previews is starting
- **WHEN** the operator lists or stops another backup preview
- **THEN** it is answered without waiting for a start to end

## REMOVED Requirements

### Requirement: Services of a backup preview are confined but not isolated from each other
**Reason**: Each backup preview now runs as its own preview user, so the limitation this requirement stated no longer exists.
**Migration**: See "Services of a backup preview are confined and isolated from each other".

### Requirement: The limits of a backup preview are the executor's
The system SHALL apply to a backup preview the maximum lifetime, the maximum number and the memory and PHP limits of the executor host's own configuration, and send the main host's default lifetime with each start.

#### Scenario: Limits of the executor
- **GIVEN** a main host whose default lifetime is 2 days and an executor whose maximum is 1 day
- **WHEN** the operator starts a backup preview without a lifetime
- **THEN** the executor refuses it saying the lifetime is out of range
