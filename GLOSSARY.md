# Glossary

The ubiquitous language of muelle: one word for one thing, in specs, code,
docs and conversation. Each change that needs new language lists it in its
`glossary.md`, which is merged here when the change is archived.

Entry format: `## Term`, a definition of one or two sentences, and an optional
`Avoid:` line with the synonyms to reject.

## Abort
A message from CI that marks an announced build as failed because it never got to deploy. It fails only the announce of the same commit and workflow run that is still the newest; otherwise the host answers `ignored`.
Avoid: cancel.

## Action
A name from a fixed list that a component agrees to run for a request, never a command line. The payload, the agent, the preview daemon and the site helper each have their own list.
Avoid: command, operation.

## Admin CLI
The command-line tool on the host with which the operator does what CI does and more (backups, backup previews, certificates, inventory), without CI.
Avoid: shell, console.

## Agent
The service that accepts agent jobs from an executor and runs a fixed list of actions. It runs on another host or on the main host itself.
Avoid: daemon, node.

## Agent job
One action that an executor asks of an agent, with an identifier, validated parameters, a state and a log. It is not a job of the host.
Avoid: task.

## Announce
A message from CI that lists a build in the listing before it is deployed, so the operator can follow it. Announcing never changes what is served.
Avoid: notify, register.

## Archive
The stored form of one backup in one destination, named after its kind, its site and a UTC time stamp. The operator gives an archive to start a backup preview.
Avoid: snapshot, backup name.

## Artifact
The build output that the CI workflow uploads and the host downloads to make a release.
Avoid: bundle, package.

## Backup
A copy of a site (its files and, for kinds that have one, a database dump) stored at a destination, with a name and a time.
Avoid: snapshot, dump (a dump is only the database part).

## Backup inventory
What each destination holds, cached with the time it was read: backups, their sizes and ages. Anything that decides (delete, restore) reads the destination, never the inventory.
Avoid: backup list, index.

## Backup preview
An environment made from a backup of a WordPress site, with its own URL, which runs where an executor says. It is not a preview in the CI sense.
Avoid: restore, clone.

## Backup preview label
The part of a backup preview's host name that identifies it: the site and six hex digits derived from the backup name.
Avoid: id, slug.

## Backup run
One execution of the backup unit over the sites that have the backup capability, one after another, writing a record of each.
Avoid: backup job (a job is a deploy request).

## Banner
The marker that muelle adds to every HTML page of a backup preview, telling that it is not the live site.
Avoid: watermark, notice.

## Capability
Something muelle does with a site: `deploy` (receiving deploys), `inventory` (reporting what the site has) or `backup` (taking backups). A site has the capabilities its kind and its options give it.
Avoid: feature.

## CI action
The composite action that CI workflows use to talk to a host: it builds and signs the payload, waits for the job to end and reports the result as a GitHub deployment.
Avoid: client (the client is the code the action runs), plugin.

## Current release
The release a slot serves. Changing it is atomic and needs no reload of the web server.
Avoid: active release, live release.

## Deploy
Asking the host to fetch an artifact of a site and serve it as a release in an environment.
Avoid: push, publish, release (as a verb).

## Destination
A place where the archives of a site are stored, one borg repository. A site can have several. A `host` destination is pruned and compacted by muelle; an `external` one never is.
Avoid: target.

## Dump directory
The directory of a site, outside the state directory, where its site helper leaves the database dump (`db.sql`) until the backup run archives it and asks for its removal.
Avoid: spool, temp directory.

## Environment
A place where one build of a site is served: `prod`, `next` or a preview. A site may restrict which environments it has.
Avoid: stage, target.

## Executor
A named way to reach an agent: this host's own (a local socket) or another host's (an address with pinned certificates). The work of a backup preview runs where its executor says.
Avoid: runner, worker (the worker is the host's deploy process).

## Gate
The access control that the operator puts in front of the listing, the previews and the hosts of muelle, except `/hooks/` and `/status/` and except previews made public. muelle does not provide it; it requires it.
Avoid: login, firewall, auth layer.

## Hardening
The measures that reduce what a visitor, a plugin, deployed content or one site can do to the host and to the other sites, such as a user and a sandbox per site, restricted paths, request limits, hiding users and disabling file edits. Some are always on and some are options of the site under `hardening`; today only WordPress sites have such options.
Avoid: lockdown, security mode.

## Host
The NixOS machine that runs muelle and serves the sites. Its configuration is the only authority on which sites, environments and paths exist.
Avoid: server, box.

## Host contract
The assumptions muelle makes about the host (an authentication gate, headers set by a proxy, certificates, DNS, services managed by NixOS) and what it asks of the operator in return.
Avoid: prerequisites, requirements of the host.

## Host domain
The single domain the host answers on: `/hooks/<site>`, `/status/<id>`, the listing, and the hosts of next and previews (`<slot>-<site>.<domain>`). A site's own production domain is a different thing.
Avoid: muelle domain, base domain.

## Job
One accepted request processed by the host, with an identifier and a status: a request from CI through the receiver or one made with the admin CLI. Each identifier is accepted once. An announce or an abort is recorded as a job but starts no worker.
Avoid: task, run (a run is GitHub's), build.

## Kind
The sort of site (static, WordPress) that decides which options it has and what muelle does with it.
Avoid: type, flavour.

## Listing
The page and the JSON file where the host shows the deployed next and preview environments and the jobs in progress or recently failed. It is rebuilt from the records of the jobs.
Avoid: dashboard, index (the file name is `index.json` and the admin CLI command is `index`, but the thing is the listing).

## Main host
The host that serves backup previews to visitors and where the operator runs `muelle preview`, as opposed to the host of a remote executor. Its own executor is the local one.
Avoid: primary, master.

## Maintenance mode
A state a site is put in while it is backed up so that its files and database are consistent. The site helper puts it on and off.
Avoid: freeze, lock.

## Next
The environment that serves the latest build of a site's non-prod branch.
Avoid: staging, canary.

## Operator
The person who runs a host and configures muelle on it through the NixOS module. They are not the CI workflow and not the maintainers of muelle.
Avoid: admin, user, customer.

## Orphan
An archive named like muelle's whose site has no backup on the host: the site was removed, or its backup was turned off.
Avoid: stale backup, dangling backup.

## Payload
The signed request that the CI action sends to the receiver. It names the site, the action, the environment and, for a deploy, the artifact.
Avoid: webhook body, message.

## Pending payload
A validated payload that the receiver saved for the worker, as the file `<stateDir>/pending/<id>.json` (mode 0600, it holds the artifact token). Creating the file is what makes the identifier of a deploy or teardown accepted once (an announce or abort claims its identifier through its job file); the worker deletes it when it starts.
Avoid: spool, queue.

## Preview
An environment for one commit of a branch, with its own URL. A preview stops existing when its branch is torn down, when the operator removes it, when it expires or when there are too many.
Avoid: review app, staging.

## Preview apex
A domain under which `next.<apex>` and `<hash>.<apex>` reach a site's next and previews, by redirect or, with public previews, directly.
Avoid: preview domain.

## Preview daemon
The privileged service that mounts and unmounts a backup preview on an executor host and runs only a fixed list of actions. It is not the site helper.
Avoid: root helper.

## Preview lifetime
How long a preview or backup preview lives. A CI preview expires when its last deploy is older than the site's limit; a backup preview has a lifetime set when it is started or extended, with a maximum.
Avoid: TTL (in prose; options may be called so).

## Prod branch
A branch allowed to deploy to `prod`. The set of them is the site's branch policy.
Avoid: release branch, main branch.

## Protocol version
The version number a payload carries, which tells the host how to read it. A payload without one is protocol 1.
Avoid: API version.

## Prune
Removal of what has expired or is surplus: releases beyond those kept, previews beyond the limit or past their lifetime. It runs on a timer or on demand.
Avoid: cleanup, garbage collection.

## Public previews
A site option that serves its next and previews on the preview apex without the gate. Previews then share a site with prod, so the operator must read the consequences first.
Avoid: open previews.

## Receiver
The host side that validates a payload against the registry and answers with the identifier and URL of a job. For a deploy or a teardown it queues the job and starts a worker; an announce or an abort only updates the listing.
Avoid: webhook (that is only the transport in front of it), server.

## Record, view and cache
The three sorts of state on the host: a record is written by whoever produces the fact, a view is rebuilt from records, and a cache holds something expensive to read. What depends on the clock is computed when reading.
Avoid: database.

## Registry
The host-wide table with one entry per site, whatever its kind: kind, domain, production URL, capabilities, and the CI options and site helper the site has. Everything that is not specific to a kind reads only the registry.
Avoid: site table, site list.

## Release
A build of a site extracted on the host and identified by its commit. A slot keeps a few of them.
Avoid: version, deployment, build (a build is what CI produces).

## Retention
The rules that say which archives a `host` destination keeps; the others are pruned.
Avoid: expiry (that is for previews).

## Site
A named unit that muelle deploys or manages on a host, with a kind and a domain. Site names and production domains are unique across kinds.
Avoid: project, app, website.

## Site helper
A small service of a site that runs a fixed list of actions as the site's own user and answers one request per connection. Only the `muelle` group can reach it.
Avoid: sidecar.

## Site inventory
What a site has deployed (static) or installed (WordPress), read through its capability and cached for WordPress. It is not the backup inventory.
Avoid: report.

## Slot
The place on the host where an environment keeps its releases and the pointer to the one it serves: `prod`, `next`, or one per preview.
Avoid: bucket, directory.

## Stale
Said of data older than its maximum age: it is treated as unknown, not as good.
Avoid: expired (that is for previews).

## Status
Where a job stands: its state (`queued`, `in_progress`, `success` or `failure`) with a message, kept in the public status file. Agent jobs have their own states.
Avoid: result.

## Status endpoint
The public, read-only URL where CI reads the status of one job without the secret. It never shows branch names.
Avoid: status API, health check.

## Sweep
The periodic removal of expired backup previews.
Avoid: cleanup.

## Teardown
Asking the host to remove every preview of a branch.
Avoid: cleanup, delete.

## Worker
The host process that downloads the artifact of a job, checks and extracts it, switches the current release and prunes.
Avoid: runner, executor (that is the backup preview's).

## Workflow run
One execution of a CI workflow. A payload may carry the link to it, the run URL, which the listing shows.
Avoid: build, job (a job is the host's).

## Retired terms

<!-- `Term`: replaced by `New term` (change that did it) -->
