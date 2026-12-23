## MODIFIED Requirements

### Requirement: The operator leaves muelle's names and paths free
The operator SHALL leave free the system users `muelle`, `muelle-backup`, `muelle-preview` and `muelle-preview-<n>`, the groups `muelle` and `muelle-site`, the users and groups named after each WordPress site's `appName`, the receiver's local port and the paths under `/run/muelle`, `/var/lib/muelle-backup`, `/var/lib/muelle-backup-dumps`, `/var/lib/muelle-preview` and `/var/cache/nginx/<appName>`, and SHALL NOT otherwise define `services.webhook`.

#### Scenario: Name taken by a human account
- **GIVEN** the operator defines `users.users.muelle.isNormalUser = true`
- **WHEN** the configuration is evaluated
- **THEN** NixOS refuses it because the user would be both a normal and a system user

#### Scenario: appName of a muelle group
- **GIVEN** a WordPress site whose `appName` is `muelle-site`
- **WHEN** the configuration is evaluated
- **THEN** it fails saying the name is the account of a service

### Requirement: The `muelle` group is the authorisation for muelle's sockets
The operator SHALL treat membership of the group `muelle` as the authorisation to submit jobs to the agent and to reach the preview daemon of backup previews, and membership of the group `muelle-site` as the authorisation to run any action of every site helper, and SHALL know that the `muelle` user is a member of both and the `muelle-backup` user only of `muelle-site`.

#### Scenario: Outside and inside the group
- **GIVEN** a user outside the `muelle-site` group and a process running as `muelle`
- **WHEN** both connect to the socket of a site helper
- **THEN** the first is refused and the second is answered

#### Scenario: The backup user
- **GIVEN** a process running as `muelle-backup`
- **WHEN** it connects to the socket of a site helper and to the socket of the agent
- **THEN** the helper answers and the connection to the agent is refused

## ADDED Requirements

### Requirement: The operator sets the limits of an executor host
The operator SHALL configure the maximum lifetime, the maximum number and the memory and PHP limits of backup previews on the executor host itself, since the main host's are not sent to it, and keep the main host's default lifetime within the executor's maximum.

#### Scenario: Limits set on the main host only
- **GIVEN** a main host with a maximum lifetime of 3 days and an executor left at the default of 1 day
- **WHEN** the operator extends a backup preview by 2 days
- **THEN** the executor refuses it as out of range

#### Scenario: Data plane with insecure jobs
- **GIVEN** an executor with an address whose jobs are declared insecure
- **WHEN** backup previews are served through the main host
- **THEN** the certificates and keys of the data plane are still needed and kept readable by `muelle` and by `nginx`
