+++
title = "Operator-visible vocabulary: names that mean two things, and renames to consider"
type = "idea"
origin = "explore"
created = 2026-12-17
labels = []
prs = []
+++

Found while checking the code against the glossary. Each rename of an option, CLI word, unit or JSON field is breaking for operators (needs `mkRenamedOptionModule` or a documented break); the glossary and the specs use the words below as they are today. Capability: all. Part of [[043]].

- **"preview" means two things**: CI preview (`keepPreviews`, `previewTtlDays`, `previewApex`, `publicPreviews`, `previewVhost`, `inventory["previews"]`) and backup preview (the `services.muelle.previews.*` tree, `muelle preview`, units `muelle-preview-*`, modules `preview*.py`, option `agent.previews`). Rename the backup side to `backupPreviews` / `muelle backup-preview` / units `muelle-backup-preview-*` and the modules to `backup_preview*.py`. Minimum: say "backup preview" in every description and help text (`previews.nix:179`, `cli.py:253`).
- **`keepPreviews` versus `maxPreviews`**: one is "slots kept per site", the other "running at once"; both are caps. Pick `maxPreviews` / `maxBackupPreviews`.
- **Lifetime**: `previewTtlDays`, `defaultTtlSeconds`, `maxTtlSeconds`, `--ttl`, and `expires` versus `expires_at`: keep `ttl` as the option and flag word, "lifetime" in prose, and use `<verb>_at` for fields (`generated` to `generated_at` in `index.json`, `expires` to `expires_at` in the preview record).
- **`state` versus `status`**: the public `/status/<id>` record has the field `state`; `muelle status` shows slots, not a job status; agent jobs use `queued/running/succeeded/failed` against `queued/in_progress/success/failure`. Rename `muelle status` to `muelle sites` or `muelle slots`, keep the JSON field, and pick one set of values (or retire the agent one). The glossary currently forbids "state" outside the status file.
- **"job" means two things**: the host's deploy request (`worker.Job`, `state.write_job`, `muelle jobs`, including `host-*` jobs of the CLI) and the agent's job (`jobs.py`, `agent.jobsDir`, `POST /jobs`). Call the second an agent job; rename `jobs.py` to `agent_jobs.py`.
- **"worker" means two things**: the deploy worker and the agent's thread pool (`agent.workers`); rename the option to `agent.threads` or `agent.concurrency`.
- **"helper"**: site helper versus the root helper of backup previews (`muelle-preview-helper`): call the second the preview daemon (`muelle-previewd`).
- **"listing" versus "index"**: `muelle index`, `muelle-index.*`, `indexVhost`, the `index/` directory; rename to `listing` (keep `index.json` and the directory), alias the CLI word.
- **"hook", "webhook", "receiver"**: docs say "webhook" for the receiver; `hookRateLimit` stays.
- **destination / repository / store / archive / dump**: descriptions say "repositories", code says `stores`, `make_stores`, cache `repositories`, unit `muelle-backups-inventory` (plural) versus `muelle-backup`; `archive.py` is artifact extraction while "archive" in backups is a borg archive (rename `archive.py` to `artifact.py`). `Destination.prune` has the values `host` and `external`, which the code calls `PRUNE_MODES`: call it the prune mode.
- **"spool"**: the payload queue (`<stateDir>/spool`) and `backups.spoolDir` where the helper leaves the dump. Rename the second to `dumpDir`.
- **"run"**: workflow run, backup run, and `previews.runDir` (runtime directory): rename `runDir` to `runtimeDir`.
- **"state" as a word**: `stateDir`, job state, preview `Record.state`, the maintenance request key `state`: use `phase` for a preview and `mode` for maintenance (internal wire key).
- **"action" has four vocabularies**: payload actions, agent actions (`preview.start`), root helper actions (`up`/`down`), site helper actions. Rename the helper's to `start/stop/extend/list/sweep`.
- **"inventory" means two things**: what is installed (`muelle inventory`) and what the destinations hold (`muelle backups`, `muelle-backup inventory`).
- **"deployments"**: the action input is GitHub's concept; write "GitHub Deployment".
- **Kinds of `acmeHost`/`domain`/`headers`/`root`** differ between static and WordPress sites, and the host-level `domain` and `acmeHost` share the names of per-site options.
- **Naming of options on both sides of previews/agent**: `previews.enable` versus `agent.previews.enable`; `executors.<n>.certFile` is the client certificate and `agent.certFile` the server one; `insecureTransport` exists on both with different scope.

Related: [[043]], [[060]].
