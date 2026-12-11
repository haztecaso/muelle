# 0001: Decoupling from external technologies

- Status: accepted
- Date: 2026-12

## Context

muelle is growing from a deploy receiver for static sites into a manager
for every site on a host: other kinds of site (WordPress first), backups,
previews built from backups, updates and checks. Each of those touches an
external technology: GitHub for artifacts, a backup tool, PHP and MariaDB,
an identity provider for the UI, other hosts.

muelle is a public, generic library. Abstracting every technology behind
interfaces now would cost a lot and guess wrong, since most have a single
user. Coupling them freely would make the first replacement a rewrite and
could leak one operator's choices (host names, networks, identity
provider) into the library.

## Decision

Ports and adapters, with one adapter until a second one is needed. What is
cheap now is getting names and module boundaries right, not abstract
interfaces: each technology lives behind a narrow module boundary shaped
like the port it would become, and gets a second adapter only when a real
user needs one.

| Technology | Boundary (port) | Status |
|---|---|---|
| GitHub | `ArtifactSource` and CI identity (payload, `artifactUrlBase`), the composite action | Stays coupled. Already mostly isolated in `download.py` and `client.py`; Forgejo would be the second adapter. |
| Backup store (borg) | `BackupStore`: create, list, info, prune, compact, delete, mount and extract (previews are the first user of `mount_command`; `extract` waits for restore) | Stays coupled: `muelle.store` holds every borg call. The database dump is one helper action of the WordPress kind (`wp db export`), the step a database component would take over. |
| Stacks (PHP and MariaDB, Node and PostgreSQL) | Components that compose a kind: `webserver`, `runtime`, `database`, `files`, each with its backup, restore and ephemeral-environment steps | Coupled for now; splitting them into components is planned. Kind code keeps the logic of each component separable. |
| Identity | Standards only: trusted forward-auth headers, OIDC if ever needed | Nothing in muelle depends on a specific provider. |
| Topology | Executors: a unix socket, or an address with pinned mutual TLS ([0003](0003-executors-and-previews.md)) | Implemented (experimental). muelle never knows host names or networks: addresses and certificates are options. |
| Notifications | Channel adapters (SMTP, Telegram, webhook) | Not started. |
| Metrics | muelle's own JSON, optional Prometheus exporter | Not started. |
| nginx, systemd, NixOS | None | Accepted base coupling: muelle is a NixOS module. |

What muelle assumes from the host is written down in the
[Host contract](../host-contract.md) and kept current by every change that
adds an assumption.

## Consequences

- Adding a second adapter means extracting an interface from working code,
  with a real second user to check it against.
- Operator-specific data (host names, networks, identity provider, backup
  destinations, site lists) reaches muelle only through options; the
  operator's configuration depends on muelle, never the reverse.
- Reviews check module boundaries: code of one technology does not spread
  across modules that do not need it.
