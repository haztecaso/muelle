# host-contract Specification

## Purpose

The host contract: what muelle assumes of the host and the operator without being able to check it, and the few promises about the host that no other spec owns. Whatever muelle does check is specified with the capability that owns it (the registry, the deploy protocol, the backups, the backup previews).

## Requirements

### Requirement: The operator brings NixOS and the module
The operator SHALL run NixOS 26.11 or later and import muelle's NixOS module, which is the only way muelle is installed and configured. muelle does not check the NixOS release.

#### Scenario: Module enabled with a site
- **GIVEN** a host that imports the module and enables it with one static site
- **WHEN** the configuration is evaluated
- **THEN** the receiver, the timers, the vhosts and the directories of the site are declared

### Requirement: The operator enables and completes nginx
The operator SHALL enable nginx through NixOS, define any access log format a site names, and provide a default vhost so that names muelle does not serve do not fall through to the first vhost. muelle adds virtual hosts, shared settings and the nginx modules WordPress sites need (brotli, and cache purge for sites with caching), which makes nginx a custom build.

#### Scenario: nginx not enabled
- **GIVEN** muelle is enabled and `services.nginx.enable` is false
- **WHEN** the configuration is evaluated
- **THEN** muelle raises no error and the virtual hosts it declares are served by nothing

#### Scenario: Undefined log format
- **GIVEN** a site names an access log format that the operator did not define
- **WHEN** the configuration is built
- **THEN** the build succeeds and nginx cannot start with that configuration

### Requirement: The operator leaves muelle's names and paths free
The operator SHALL leave free the system users `muelle`, `muelle-backup` and `muelle-preview`, the group `muelle`, the users and groups named after each WordPress site's `appName`, the receiver's local port and the paths under `/run/muelle`, `/var/lib/muelle-backup`, `/var/lib/muelle-backup-dumps`, `/var/lib/muelle-preview` and `/var/cache/nginx/<appName>`, and SHALL NOT otherwise define `services.webhook`.

#### Scenario: Name taken by a human account
- **GIVEN** the operator defines `users.users.muelle.isNormalUser = true`
- **WHEN** the configuration is evaluated
- **THEN** NixOS refuses it because the user would be both a normal and a system user

### Requirement: The clocks agree
The operator SHALL keep the clock of the host, of CI and of every executor host within the allowed skew of each other (300 seconds unless changed), for example with NTP.

#### Scenario: Clock too far off
- **GIVEN** the host clock differs from the payload's time by more than the allowed skew
- **WHEN** the payload arrives
- **THEN** it is refused as stale or future

### Requirement: The network lets the parties reach each other
The operator SHALL let the host reach the artifact source (the GitHub API by default), the remote backup destinations and, for WordPress update checks, the outside network, SHALL let the CI workflow reach the host domain over HTTPS, and SHALL open in the host's firewall the ports of an agent and of the previews' data plane, since muelle opens none.

#### Scenario: Artifact source unreachable
- **GIVEN** the host cannot reach the artifact source
- **WHEN** a deploy is accepted
- **THEN** the job ends `failure` and the served release does not change

#### Scenario: Agent port closed
- **GIVEN** the firewall blocks the agent's port
- **WHEN** the operator runs `muelle preview list`
- **THEN** the command fails saying it cannot reach the agent

### Requirement: The operator provides the certificates
The operator SHALL provide ACME certificates for every name muelle serves, which muelle only names and never creates or checks: `services.muelle.acmeHost` for the host domain and its wildcard (also used by backup previews), each static site's `acmeHost`, the wildcard of each static site's preview apex, and each WordPress site's `acmeHost`. Wildcard certificates need a DNS provider that can answer ACME challenges.

#### Scenario: Certificate not declared
- **GIVEN** a site whose certificate name no certificate of the host defines
- **WHEN** the configuration is evaluated
- **THEN** muelle raises no error, and nginx cannot load a certificate that does not exist when it starts

### Requirement: DNS is the operator's
The operator SHALL create the DNS records that point the host domain, its wildcard, the site domains and the preview apex wildcards at the host; muelle creates none.

#### Scenario: No record for a preview
- **GIVEN** no DNS record covers the host name of a preview
- **WHEN** CI deploys a preview
- **THEN** the job succeeds, because the host never resolves the preview's name

### Requirement: The operator provides the gate
The operator SHALL provide any access control for the listing, `next` and the previews through the gate options, which muelle merges into those vhosts without knowing what it does, SHALL restrict only `location /` of the host domain so that `/hooks/` and `/status/` stay reachable from CI, and SHALL treat the content of previews as untrusted content on a site shared with the listing, for example by using gate cookies that are not shared across subdomains.

#### Scenario: No gate
- **GIVEN** no gate is configured
- **WHEN** anyone opens the listing
- **THEN** branch names and URLs are visible

#### Scenario: Gate on the root only
- **GIVEN** the operator gates `/` of the host domain through `indexVhost`
- **WHEN** CI posts to a hook while a visitor without credentials is refused the listing
- **THEN** CI succeeds

### Requirement: The operator provides the secret files
The operator SHALL create, outside the Nix store, the secret file of each site deployed from CI and the passphrase and key file of each backup destination, readable by root, which muelle hands to its units as systemd credentials: each site's secret to the receiver, the destinations' credentials to the backup units and the backup preview store unit.

#### Scenario: Secret of another site
- **GIVEN** a payload signed with the secret of `site-a`
- **WHEN** it is sent to the hook of `site-c`
- **THEN** it is refused

### Requirement: The operator prepares the backup destinations
The operator SHALL initialise the borg repository of each destination, put the host key of a remote destination in the host's known hosts, since muelle never asks a question on connection, leave `passphraseFile` unset for an unencrypted destination, and make a destination at a local path writable by the backup units, whose file system is otherwise read-only to them. muelle installs borg, whose version must support mounting without a lock (1.2 or later).

#### Scenario: Unknown host key
- **GIVEN** a remote destination whose host key is not known
- **WHEN** a backup runs
- **THEN** the connection fails and the run records the error for that destination

### Requirement: The operator chooses the MariaDB package and accepts muelle's use of it
The operator SHALL set `services.mysql.package` when any WordPress site is declared, since muelle enables MariaDB itself but names no package, and SHALL accept that muelle puts that package's client tools on the site helpers' path and, unless `registerMysqlBackup` is off, adds the site databases to `services.mysqlBackup`.

#### Scenario: No MariaDB package
- **GIVEN** a WordPress site and no `services.mysql.package`
- **WHEN** the configuration is evaluated
- **THEN** evaluation fails because that option has no value

### Requirement: The `muelle` group is the authorisation for muelle's sockets
The operator SHALL treat membership of the group `muelle` as the authorisation to run any action of every site helper, to submit jobs to the agent and to reach the preview daemon of backup previews, and SHALL know that the `muelle-backup` user is a member.

#### Scenario: Outside and inside the group
- **GIVEN** a user outside the `muelle` group and a process running as `muelle`
- **WHEN** both connect to the socket of a site helper
- **THEN** the first is refused and the second is answered

### Requirement: The operator prepares executor hosts
The operator SHALL, for a remote executor, create the certificates and keys of the agent and the main host, keep the keys private and readable by `muelle` (and by the group `nginx` where nginx loads them), keep them outside the Nix store and replace them before they expire, since muelle never rotates them; SHALL give the agent's certificate the host name of the data address; and SHALL provide on the executor host FUSE, overlay file systems and cgroup v2.

#### Scenario: Different server certificate
- **GIVEN** a main host that pins a certificate other than the agent's
- **WHEN** it submits a job
- **THEN** the executor reports that it cannot reach the agent

### Requirement: WordPress roots are outside home directories
The operator SHALL place the `root` of each WordPress site outside `/home`, since the site helper has no access to home directories.

#### Scenario: Root under /home
- **GIVEN** a WordPress site whose `root` lies under `/home`
- **WHEN** the configuration is evaluated
- **THEN** muelle raises no error, and the site's helper is declared without access to home directories

### Requirement: The system keeps no GitHub credential
The system SHALL NOT keep a GitHub credential on the host: the token to download an artifact arrives in the signed payload of each job, is saved as a pending payload readable only by `muelle` that the worker deletes when it starts (and that the host deletes after a day if the worker never did), and appears in no job record, status or journal of the receiver.

#### Scenario: Deploy
- **GIVEN** a signed deploy payload with a token
- **WHEN** the job runs
- **THEN** the token is not in the job's status, in its record or in the receiver's journal

#### Scenario: Pending payload that was never picked up
- **GIVEN** a pending payload older than a day
- **WHEN** the host cleans its temporary files
- **THEN** the payload is deleted
