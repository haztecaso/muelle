# site-registry Specification

## Purpose

Every site of every kind is declared in its kind's own options and listed in one registry, from which muelle derives its hooks, credentials, directories, config and site helpers. The site helper lets muelle run a fixed list of actions as a site's own user.

## Requirements

### Requirement: Kinds have their own option namespace
The system SHALL give each kind its own option namespace, `services.muelle.<kind>.sites.<name>`, in which the kind declares only the options that make sense for it.

#### Scenario: A static site and a WordPress site
- **GIVEN** the operator declares `site-a` under the static kind and `site-b` under the WordPress kind
- **WHEN** the operator sets `repo` on `site-b`
- **THEN** the host configuration is rejected because a WordPress site has no `repo` option

### Requirement: Every site is in the registry
The system SHALL list every declared site, whatever its kind, in the registry with its name, kind, domain, production URL and capabilities, and with the CI options and the site helper of the sites that have them.

#### Scenario: Two kinds in one registry
- **GIVEN** a static site `site-a` on `site-a.test` and a WordPress site `site-b` on `site-b.test`
- **WHEN** the host configuration is evaluated
- **THEN** the registry has two entries whose kinds are `static` and `wordpress` and whose production URLs are `https://site-a.test` and `https://site-b.test`

### Requirement: Capabilities follow the kind and its options
The system SHALL give a static site the capabilities `deploy` and `inventory`, and a WordPress site the capability `inventory` plus `backup` when backup destinations are configured and the site's backup option is on.

#### Scenario: WordPress site without backup destinations
- **GIVEN** a WordPress site and no backup destinations
- **WHEN** the host configuration is evaluated
- **THEN** the site's capabilities are only `inventory`

#### Scenario: WordPress site with backup destinations
- **GIVEN** a WordPress site and at least one backup destination
- **WHEN** the site's `backup.enable` is left at its default
- **THEN** its capabilities are `inventory` and `backup`

#### Scenario: Backup turned off for one site
- **GIVEN** at least one backup destination and `backup.enable = false` on a WordPress site
- **WHEN** the host configuration is evaluated
- **THEN** its capabilities are only `inventory`

### Requirement: Sites deployed from CI carry CI options
The system SHALL give every site deployed from CI the options `repo`, `secretFile`, `envs`, `prodBranches`, `prodUrl` and `previewTtlDays`, and record them in the site's registry entry.

#### Scenario: Defaults
- **GIVEN** a static site that sets only `repo`, `secretFile` and a domain
- **WHEN** the host configuration is evaluated
- **THEN** its environments are `prod`, `next` and `preview`, its prod branches are `main`, and its previews expire after the host-wide number of days (30 unless the operator changes it)

#### Scenario: Restricting environments
- **GIVEN** the operator sets `envs = [ "prod" ]` on a site
- **WHEN** the host configuration is evaluated
- **THEN** the registry entry of the site lists only `prod`

#### Scenario: Any branch may deploy to prod
- **GIVEN** the operator sets `prodBranches = null` on a site
- **WHEN** the host configuration is evaluated
- **THEN** the registry entry has no prod-branch restriction

### Requirement: Sites of kinds not deployed from CI have no CI options
The system SHALL record no CI options for a WordPress site and give it no deploy capability.

#### Scenario: WordPress site
- **GIVEN** a WordPress site
- **WHEN** the registry is read
- **THEN** its CI options are empty and no hook exists for it

### Requirement: At least one site is declared
The system SHALL refuse a host configuration that enables muelle without declaring any site of any kind.

#### Scenario: No sites
- **GIVEN** muelle is enabled and no kind declares a site
- **WHEN** the host configuration is evaluated
- **THEN** it fails with a message that starts `services.muelle: no sites declared`

### Requirement: Site names are valid and unique across kinds
The system SHALL accept only site names that match `[a-z0-9][a-z0-9-]*` and are not `prod` or `next`, and SHALL refuse two sites with the same name even when they are of different kinds.

#### Scenario: Invalid name
- **GIVEN** a static site named `Bad_name` or `next`
- **WHEN** the host configuration is evaluated
- **THEN** it fails naming the site and the allowed pattern

#### Scenario: Same name in two kinds
- **GIVEN** a static site and a WordPress site both named `site-a`
- **WHEN** the host configuration is evaluated
- **THEN** it fails saying `site-a` is declared more than once and that site names are unique across kinds

### Requirement: Production domains are unique across kinds
The system SHALL refuse two sites that declare the same `domain`, whatever their kinds, and a site whose `domain` or `previewApex` is the host domain (its vhost would merge with the host's), and SHALL not count sites without a domain as clashing.

#### Scenario: Shared domain
- **GIVEN** two sites that both declare the domain `shared.test`
- **WHEN** the host configuration is evaluated
- **THEN** it fails naming both sites and the domain

#### Scenario: Host domain
- **GIVEN** a static site whose `domain` is the host domain
- **WHEN** the host configuration is evaluated
- **THEN** it fails naming the site and the domain

#### Scenario: Sites without a domain
- **GIVEN** two static sites that declare no domain and different production URLs
- **WHEN** the host configuration is evaluated
- **THEN** they do not clash

### Requirement: One hook and one credential per deployable site
The system SHALL expose one hook, `/hooks/<site>`, and one credential per site that has the deploy capability, the credential being the site's secret file, and SHALL expose neither for other sites. It SHALL also create `<baseDir>/<site>`, owned by `muelle`, for each such site and none for the others.

#### Scenario: Mixed host
- **GIVEN** static sites `site-a` and `site-c` and a WordPress site `site-b`
- **WHEN** the host configuration is evaluated
- **THEN** hooks exist for `site-a` and `site-c` only, and each hook is verified with the secret file of its own site

#### Scenario: Directory of a deployable site
- **GIVEN** a static site `site-a` and the default `baseDir`
- **WHEN** the host is activated
- **THEN** `/var/www/muelle/site-a` exists, owned by `muelle`, and no directory is created for a WordPress site

### Requirement: Core derives the config of every site from the registry
The system SHALL write, for every site in the registry, an entry of the config read by muelle's own processes with its kind, domain, production URL, capabilities, deploy options (repository, environments, prod branches, preview lifetime, the URL prefix artifacts must come from), site helper (user and socket) and the kind's own fields.

#### Scenario: Static and WordPress sites
- **GIVEN** a static site `site-a` and a WordPress site `site-b`
- **WHEN** the config is generated
- **THEN** it has an entry for each, the static entry has deploy options and no helper, and the WordPress entry has a helper and no deploy options

### Requirement: Every site with a helper gets a socket and a service
The system SHALL declare, for each site whose registry entry has a site helper, a socket at `/run/muelle/site/<site>.sock` and a service started for each connection, and SHALL declare none for sites without one.

#### Scenario: Static sites only
- **GIVEN** a host with only static sites
- **WHEN** the host configuration is evaluated
- **THEN** no site helper socket exists

#### Scenario: WordPress site
- **GIVEN** a WordPress site `site-b`
- **WHEN** the host is activated
- **THEN** the socket `muelle-site-site-b` is active

### Requirement: Only the muelle group can reach a site helper
The system SHALL make each site helper socket readable and writable by root and the `muelle` group only (mode `0660`), so that the socket's permissions are the only authorization.

#### Scenario: Another user
- **GIVEN** a user outside the `muelle` group
- **WHEN** it connects to the socket of a site helper
- **THEN** the connection is refused

#### Scenario: A muelle process
- **GIVEN** a process running as `muelle`
- **WHEN** it connects to the socket and sends a valid request
- **THEN** the helper answers

### Requirement: A site helper runs as the site's own user
The system SHALL run each site helper as the system user the site's kind names (for a WordPress site, its `appName`), and the helper SHALL refuse to run as anyone else.

#### Scenario: Wrong user
- **GIVEN** a helper process started as a user other than the site's
- **WHEN** it receives a request
- **THEN** it answers an error saying it is running as the wrong user and does nothing

### Requirement: A site helper serves one JSON request per connection
The system SHALL read one JSON request line of at most 64 KiB, `{"action": ..., "params": {...}}` with `params` optional, from each connection, run it, answer one JSON line (`{"ok": true, "result": ...}` or `{"ok": false, "error": ...}`) and close the connection.

#### Scenario: Malformed request
- **GIVEN** a connection that sends text that is not a JSON object, or an object with keys other than `action` and `params`, or `params` that is not an object, or more than 64 KiB
- **WHEN** the helper reads it
- **THEN** it answers `ok` false with an error and runs nothing

#### Scenario: Unexpected failure
- **GIVEN** an action that fails for a reason it does not report
- **WHEN** the helper answers
- **THEN** the caller sees `internal error` and the details are only in the host's journal

### Requirement: A site helper runs only a fixed list of actions
The system SHALL run only actions on the fixed list of the site's kind (for WordPress: `inventory`, `maintenance`, `dump` and `cleanup`) and refuse any other name.

#### Scenario: Unknown action
- **GIVEN** a process running as `muelle`
- **WHEN** it sends `{"action": "rm"}` to a WordPress site's socket
- **THEN** the answer is `{"ok": false, "error": "unknown action 'rm'"}`

### Requirement: A site helper is sandboxed
The system SHALL run each helper request with a read-only file system except for the paths the kind asks to write, no access to home directories, a private temporary directory, no capabilities, no privilege gain and no new namespaces, and SHALL allow it only unix and IP network connections.

#### Scenario: Site not backed up
- **GIVEN** a WordPress site without the backup capability
- **WHEN** its helper runs
- **THEN** it cannot write under the site's root

#### Scenario: Site backed up
- **GIVEN** a WordPress site with the backup capability
- **WHEN** its helper runs
- **THEN** it may write under the site's root and under the site's dump directory, and to no other persistent path

### Requirement: Site helper limits are configurable
The system SHALL limit each helper request to `siteHelper.memoryMax` memory (default 512M), `siteHelper.cpuQuota` CPU (default 50%) and `siteHelper.timeoutSec` seconds (default 120), and SHALL serve at most `siteHelper.maxConnections` (default 4) requests at once per site, refusing further connections until one ends.

#### Scenario: Request outlives the timeout
- **GIVEN** `timeoutSec` is 120
- **WHEN** a helper request runs longer
- **THEN** it is stopped and the caller sees that the helper closed the connection without answering

#### Scenario: Operator raises the limits
- **GIVEN** the operator sets `siteHelper.timeoutSec = 600`
- **WHEN** the host is activated
- **THEN** each helper request may run for 600 seconds

### Requirement: Site inventory depends on the kind
The system SHALL let `muelle inventory` report, for each site, its kind, the time it was generated and the kind's own fields, reading a static site's slots directly each time and asking the helper of a site that has one, whose answer it caches under the state directory, refreshes daily and keeps, marked with an error, when a refresh fails.

#### Scenario: Static site
- **GIVEN** a static site
- **WHEN** the operator runs `muelle inventory site-a`
- **THEN** the answer lists its slots, releases and last job, and nothing is cached

#### Scenario: Site with a helper
- **GIVEN** a WordPress site
- **WHEN** the operator runs `muelle inventory site-b --refresh`
- **THEN** the helper is asked and the answer is cached under the state directory

#### Scenario: Helper fails at refresh
- **GIVEN** a cached inventory of a WordPress site
- **WHEN** a refresh finds its helper not answering
- **THEN** the last good inventory stays, marked with the error
