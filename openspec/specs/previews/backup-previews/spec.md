# backup-previews Specification

## Purpose

How the operator starts, follows, extends and stops a backup preview of a WordPress site made from one of its archives, what it contains and can reach, and how executors and agents let it run on the main host or on another host. Backup previews are experimental and are not the previews that CI makes.

## Requirements

### Requirement: Backup previews are opt-in and experimental
The system SHALL refuse the `muelle preview` commands with a message unless backup previews are enabled on the host, which needs at least one backup destination.

#### Scenario: Not enabled
- **GIVEN** a host where backup previews are not enabled
- **WHEN** the operator runs `muelle preview start blog`
- **THEN** it fails saying backup previews are not enabled on this host

### Requirement: A backup preview starts from a named archive or the latest one
The system SHALL start a backup preview of a WordPress site that has backups from the archive named on the command line, or else from the latest archive that the backup inventory knows for the site in the chosen destination (the first destination by name unless one is given), and print its label, URL, state and expiry as JSON.

#### Scenario: Latest archive
- **GIVEN** site `blog` with archives in a destination
- **WHEN** the operator runs `muelle preview start blog`
- **THEN** a backup preview of the latest known archive starts and the output has its label, its URL `https://<label>.<host domain>/`, the state `ready` and the time it expires

#### Scenario: No archive known
- **GIVEN** the backup inventory knows no archive of the site in that destination and none is named
- **WHEN** the operator starts a backup preview
- **THEN** it fails saying no archive is known and that one must be named

### Requirement: A backup preview shows the site as of the archive
The system SHALL serve a backup preview with the files of the archive (minus what the backup excluded) and its database, and SHALL show the site rather than its maintenance page when the archive was taken in maintenance mode.

#### Scenario: Old content
- **GIVEN** an archive taken before a page was edited
- **WHEN** the operator opens its backup preview
- **THEN** the page shows the old text

#### Scenario: Archive taken in maintenance mode
- **GIVEN** an archive taken while the site was in maintenance mode
- **WHEN** a visitor opens its backup preview
- **THEN** they see the site, not the maintenance page

### Requirement: A backup preview never changes the site or the archive
The system SHALL leave the live site, its database and the archive untouched by whatever is done in a backup preview, SHALL mount the archive read-only, and SHALL keep the changes made to the preview's own copy of the database and its sessions only until the backup preview ends.

#### Scenario: Saving in the admin
- **GIVEN** a backup preview
- **WHEN** a user saves a setting in its admin
- **THEN** it shows in the backup preview and the live site does not change, and after the backup preview is stopped starting it again shows the original setting

#### Scenario: Writing into the archive
- **GIVEN** a running backup preview
- **WHEN** something tries to create a file in the mounted archive
- **THEN** it fails

### Requirement: A backup preview has a URL fixed by the archive
The system SHALL serve a backup preview at `<site>-<six hex digits>.<host domain>`, the digits derived from the archive's name, so that the same archive always has the same URL and starting it again returns the running one without a new start.

#### Scenario: Starting twice
- **GIVEN** a running backup preview of one archive
- **WHEN** the operator starts it again
- **THEN** the same label and URL come back, marked as existing, and its expiry is unchanged

#### Scenario: Site name too long
- **GIVEN** a site whose name would make the label longer than 63 characters
- **WHEN** a start is requested
- **THEN** it is refused saying the name is too long for a host name

### Requirement: Backup previews are behind the gate
The system SHALL serve every backup preview under the host domain with the host's wildcard certificate and behind the operator's gate.

#### Scenario: A gate in place
- **GIVEN** the operator configured a gate that answers 401 to visitors without credentials
- **WHEN** such a visitor opens a backup preview
- **THEN** the answer is 401

### Requirement: Backup previews are marked and rewritten for their URL
The system SHALL add to every HTML page of a backup preview a small banner naming the site, the archive and the time left, rewrite the site's own address to the preview's host in HTML, CSS, JavaScript and JSON, hide the site's content security policy, and send `noindex, nofollow` and `no-store`.

#### Scenario: Page of a backup preview
- **GIVEN** a backup preview of `blog.test`
- **WHEN** a visitor loads a page
- **THEN** the page includes the banner script, its links point to the preview's host and not to `blog.test`, and the response forbids indexing and caching

#### Scenario: Facts for the banner
- **GIVEN** a running backup preview
- **WHEN** its `/__muelle/preview.json` is requested
- **THEN** it returns the site, the archive name, the creation time and the expiry

### Requirement: Nothing a backup preview does leaves the host
The system SHALL run the PHP and the database of a backup preview with no network, so that calls to outside services fail, and SHALL switch off mail, file modifications through the admin, automatic updates and WordPress's scheduled tasks.

#### Scenario: Plugin calls out
- **GIVEN** a plugin in the backed-up site that calls an outside address
- **WHEN** a visitor triggers it in the backup preview
- **THEN** the call fails and nothing is sent

### Requirement: A backup preview has a lifetime
The system SHALL give a backup preview a lifetime of 60 seconds up to the host's maximum (24 hours unless changed), the host's default (one hour unless changed) when none is given, accepting durations such as `90m` or `2h` (a bare number is seconds), and SHALL refuse a lifetime outside that range. `muelle preview extend` SHALL set the expiry of a running backup preview to the given duration counted from now, within the same range, and update the expiry shown in its banner.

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

#### Scenario: Unknown label
- **GIVEN** no running backup preview with the label
- **WHEN** the operator extends it
- **THEN** it fails saying there is no running backup preview of that label

### Requirement: A backup preview ends when stopped or expired
The system SHALL stop a backup preview on request and SHALL end, within about a minute after its expiry, every backup preview whose time is up, in both cases removing everything it created (mounts, writable layer, database) so that its URL stops serving, and SHALL also remove the leftovers of crashed or failed starts that no record accounts for. Stopping a label with nothing to remove succeeds and says `stopped: false`.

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

### Requirement: Backup previews are listed
The system SHALL list the backup previews of the executor that have a record as JSON with, for each, its label, site, archive name, destination, public and origin hosts, state, creation and expiry times, the seconds remaining and whether it expired, computed at the moment of reading.

#### Scenario: List
- **GIVEN** one backup preview with 40 minutes left
- **WHEN** the operator runs `muelle preview list`
- **THEN** its entry shows 2400 seconds remaining and not expired

### Requirement: A start is refused when it is not allowed
The system SHALL refuse to start a backup preview, creating nothing, when the executor already runs the maximum number (3 unless changed), when the site is not a WordPress site with backups or has no domain, when the archive is not a WordPress archive of that very site, when the destination is not one the host has, when the label equals that of a running backup preview of another archive, or when the same backup preview is still starting.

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

#### Scenario: Unknown destination
- **GIVEN** a destination that is not configured
- **WHEN** a start names it
- **THEN** it is refused listing the known ones

#### Scenario: Label clash
- **GIVEN** a running backup preview of one archive and another archive of the same site with the same six digits
- **WHEN** the operator starts the second
- **THEN** it is refused saying the other one must be stopped first

### Requirement: A start that fails leaves nothing
The system SHALL report, with the reason and the unit that failed, a start whose archive cannot be mounted or whose database cannot be loaded, and SHALL remove everything the attempt created.

#### Scenario: Archive that no longer exists
- **GIVEN** a well-formed name of an archive that is not in the destination
- **WHEN** the operator starts it
- **THEN** the command fails with the executor's message and no mount or directory of it remains

### Requirement: The executor is chosen by the operator
The system SHALL run backup previews on the executor the operator names, which by default is the agent of this host, reached either through a unix socket of this host or over the network, and SHALL refuse a configuration that names an executor that is not declared, or an executor with both a socket and an address or with neither, or with an address and no certificates (unless the transport is declared insecure), whether or not the host runs an agent.

#### Scenario: Both given
- **GIVEN** an executor configured with both a socket and an address, on a host with or without the agent
- **WHEN** the operator evaluates the host configuration
- **THEN** it fails asking for exactly one

#### Scenario: Address without certificates
- **GIVEN** an executor with an address and no certificates, and no `insecureTransport`
- **WHEN** the operator evaluates the host configuration, with or without the agent
- **THEN** it fails saying the address needs certificates

#### Scenario: Unknown executor
- **GIVEN** backup previews name an executor that is not declared
- **WHEN** the operator evaluates the configuration
- **THEN** it fails

### Requirement: A remote executor serves its previews through the main host
The system SHALL, when the executor is another host, run the start, stop, extend and list there and still serve each backup preview at the same URL on the main host, which proxies to the executor and adds the banner and the rewriting. The executor host SHALL need only the agent, the backup destinations and nginx for the main host, not the site's own services, vhosts or domain.

#### Scenario: Remote preview
- **GIVEN** an executor on another host
- **WHEN** the operator starts a backup preview
- **THEN** the output is the same as locally, the files and database live on the executor, and the URL on the main host serves the preview with the banner

#### Scenario: Bare executor
- **GIVEN** a host with the agent and backup previews but no muelle site or domain
- **WHEN** the main host sends a start
- **THEN** it succeeds

### Requirement: The transport to an executor is authenticated
The system SHALL accept jobs over the network only from the one client certificate the agent pins, presented by a client that itself accepts only the agent's pinned certificate, SHALL serve backup previews to the main host over mutual TLS with pinned certificates, and SHALL use plain HTTP for the jobs only when the operator switched on insecure transport.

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

### Requirement: The agent and the preview daemon run a fixed list of actions
The system SHALL let the agent accept only the actions to start, stop, extend and list backup previews and refuse any other action name, a body that is not exactly an id, a time, an action and its parameters, a body over 64 KiB, and an unknown path, and SHALL let the preview daemon of an executor accept only start, stop, extend, list and the sweep of expired ones, reachable only by root and the `muelle` group.

#### Scenario: Unknown action
- **GIVEN** a job named `run.command`
- **WHEN** it is submitted to the agent
- **THEN** it is refused as an unknown action and nothing runs

#### Scenario: Other user
- **GIVEN** a user outside the `muelle` group
- **WHEN** it connects to the preview daemon's socket
- **THEN** the connection is refused

### Requirement: The agent refuses stale and repeated jobs
The system SHALL refuse a job whose timestamp differs from the agent's clock by more than the allowed skew (300 seconds unless changed) and a job whose identifier was already used.

#### Scenario: Replay
- **GIVEN** a job that was accepted
- **WHEN** the same submission arrives again
- **THEN** it is refused as already existing

#### Scenario: Clock skew
- **GIVEN** a job stamped ten minutes off
- **WHEN** it is submitted
- **THEN** it is refused as out of range

### Requirement: The preview daemon validates what a job asks for
The system SHALL refuse a start whose parameters are not exactly the expected ones, whose archive is not a WordPress archive of the named site, whose paths are not plain absolute paths without `..`, whose destination the executor does not have, whose host is not the label under a domain, or whose lifetime is out of range, and SHALL put the reason in the job's record.

#### Scenario: Path escape
- **GIVEN** a start naming a site path containing `..`
- **WHEN** the preview daemon receives it
- **THEN** the job fails with a message about the path

### Requirement: Jobs can be followed and failures are visible
The system SHALL keep a record and a log of every job that the executor can be asked for, report the executor's refusal or failure message to the operator with the log, and mark jobs left unfinished by an agent restart as failed with that reason without stopping backup previews that already run.

#### Scenario: Agent restart
- **GIVEN** a start still in progress
- **WHEN** the agent restarts
- **THEN** the job is recorded as failed with `agent restarted`, and backup previews that were already running keep running

### Requirement: Services of a backup preview are confined but not isolated from each other
The system SHALL run the database, import, PHP and web services of a backup preview as one dedicated unprivileged user with no capabilities, a restricted filesystem view and a memory limit each, so that all backup previews of one executor run as the same user and are not isolated from each other.

#### Scenario: Same user
- **GIVEN** two running backup previews on one executor
- **WHEN** their services are inspected
- **THEN** they run as the same unprivileged user

### Requirement: Mounting an archive does not stop backups
The system SHALL mount an archive without locking its repository, so scheduled backups keep running, and a backup preview whose archive is deleted from the destination while it runs may fail with read errors.

#### Scenario: Backup run during a backup preview
- **GIVEN** a running backup preview
- **WHEN** a backup run writes to the same destination
- **THEN** the run is not blocked by the backup preview
