# Summary

[Introduction](introduction.md)

# Getting started

- [Host setup](getting-started/host-setup.md)
- [Your first workflow](getting-started/first-workflow.md)

# Guides

- [Environments and URLs](guides/environments.md)
- [Gating previews](guides/previews.md)
- [WordPress sites](guides/wordpress.md)
- [Backups](guides/backups.md)
- [Backup previews and executors](guides/backup-previews.md)
- [Following deploys in the listing](guides/listing.md)
- [Operating the host](guides/operating.md)
- [Migrating an existing site](guides/migrating.md)
- [Versioning and pinning the action](guides/versioning.md)
- [Upgrade notes](guides/upgrading.md)

# Explanation

- [Architecture](explanation/architecture.md)
- [Host contract](explanation/host-contract.md)
- [Security model](explanation/security.md)
- [Protocol versioning](explanation/protocol.md)
- [Decisions](explanation/decisions/index.md)
  - [0001: Decoupling](explanation/decisions/0001-decoupling.md)
  - [0002: Records, derived views and caches](explanation/decisions/0002-derived-state.md)
  - [0003: Executors and backup previews](explanation/decisions/0003-executors-and-previews.md)

# Reference

- [NixOS options](reference/options.md)
- [Action inputs and outputs](reference/action.md)
- [Admin CLI](reference/cli.md)
- [Payload and status API](reference/payload.md)
- [Files on the host](reference/files.md)
- [Python modules]()
  - [agent](reference/python/agent.md)
  - [agentd](reference/python/agentd.md)
  - [archive](reference/python/archive.md)
  - [backup](reference/python/backup.md)
  - [backup_config](reference/python/backup_config.md)
  - [backup_inventory](reference/python/backup_inventory.md)
  - [cache](reference/python/cache.md)
  - [certs](reference/python/certs.md)
  - [cli](reference/python/cli.md)
  - [client](reference/python/client.md)
  - [config](reference/python/config.md)
  - [download](reference/python/download.md)
  - [executor](reference/python/executor.md)
  - [executor_config](reference/python/executor_config.md)
  - [helper](reference/python/helper.md)
  - [index](reference/python/index.md)
  - [inventory](reference/python/inventory.md)
  - [jobs](reference/python/jobs.md)
  - [preview](reference/python/preview.md)
  - [preview_actions](reference/python/preview_actions.md)
  - [preview_cmd](reference/python/preview_cmd.md)
  - [preview_config](reference/python/preview_config.md)
  - [preview_steps](reference/python/preview_steps.md)
  - [previewd](reference/python/previewd.md)
  - [protocol](reference/python/protocol.md)
  - [prune](reference/python/prune.md)
  - [receive](reference/python/receive.md)
  - [sites](reference/python/sites.md)
  - [state](reference/python/state.md)
  - [store](reference/python/store.md)
  - [wordpress](reference/python/wordpress.md)
  - [worker](reference/python/worker.md)

# Development

- [Development](development.md)
