+++
name = "baseline-specs"
description = "Describe what muelle does today as 13 capability specs and the first project glossary, with a few small code fixes where code and specs diverge."
created_at = "2026-12-17T02:10:54Z"
backlog = [54, 61, 62, 63, 64, 65, 66, 67, 68, 70, 71, 72, 73, 74]
last_implementation_at = "2026-12-23T00:59:43Z"

[created_by]
tool = "Claude Code"

[created_by.model]
name = "Claude Sonnet"
version = "5.5"
reasoning_effort = "low"

[implemented_by]
tool = "Claude Code"

[implemented_by.model]
name = "Claude Sonnet"
version = "5.5"
reasoning_effort = "low"
+++

# Baseline specs

## Goal

Give muelle its first specs and glossary, derived from the code and tests as they are today, so that later changes can be written as deltas and the documentation can be rewritten from them.

## Decisions

- One change creates all 13 capabilities, with only ADDED requirements, so the glossary stays one coherent vocabulary.
- Capabilities follow durable domain behaviour, in folders by group (`deploy`, `previews`, `sites`, `backups`, `operations`), not the modules of the code.
- A spec promises only what the code does today and a test or a read of the code shows. Where the code has a bug or an accident, the spec says nothing or is narrowed to what is deliberate, and the finding is a backlog item (045 to 060) instead of a requirement.
- Code and tests win over the documentation. The disagreements are fixed when the documentation is rewritten.
- Only small, safe code fixes belong to this change (the last three phases): the ones with their own backlog items. Bugs, product decisions and operator-visible renames stay in the backlog.
- `host-contract` keeps only assumptions the operator must satisfy and muelle cannot check; behaviour that another spec owns is not repeated there.
- The phases below are the maintainer's review of the specs against the code, one group at a time.
- The CI action is unchanged by this change, except for the small client fixes of the last phase, which keep its inputs and outputs.
- The backlog items 045 to 060 hold the findings the specs do not promise. The small fixes of the last three phases were split out of them into items of their own (054, 061 to 068, 070 to 074), so that this change resolves each of those entirely; the rest of 045 to 060 stays open.
- A directory without an index answers 403 on the static hosts: the spec promises 404 only for URLs that name neither a file nor a directory, and item 058 keeps the rest. The WordPress requirement that only the site's own headers are sent stays, worded as the current behaviour of an experimental kind, until item 033 decides.
- Out of scope: the rest of those items, rewriting the documentation, retiring the ADRs, and behaviour that is still only an open backlog item (restores, alerts, web UI, automatic WordPress init).

## Phases

### Phase 1: review of deploy

Read and correct `deploy-protocol`, `ci-action`, `artifact-deployment` and `environments`.

Related backlog items: 045 (worker), 046 (receiver), 047 (CI action).

**Tests**

- `openspec validate baseline-specs --strict`: the specs keep the format.

- [x] Read each requirement against the code, the unit and property tests and the deploy subtests of `tests/vm.nix`; correct or drop what is not true.
- [x] Settle whether the failure status of a rejected request and the run URL of GitHub Enterprise need a requirement: no, the specs say only that a rejection is an HTTP failure with its reason and that the run URL is sent for github.com (items 046 and 047).
- [x] Run `scripts/check run` (the checks the changed files require, up to tier 1) and check the phase's behaviour. Fix issues if any.

### Phase 2: review of previews

Read and correct `preview-environments` and `backup-previews`.

Related backlog items: 051 (lifecycle), 052 (privileges and sandbox), 053 (executor assertions), 058 (apex vhosts).

**Tests**

- `openspec validate baseline-specs --strict`: the specs keep the format.

- [x] Read each requirement against the code and the preview and executor subtests of `tests/vm.nix` and `tests/vm-executor.nix`.
- [x] Check that no requirement claims what backlog item 052 lists as unverified (sandbox, writable uploads, data plane transport).
- [x] Run `scripts/check run` (the checks the changed files require, up to tier 1) and check the phase's behaviour. Fix issues if any.

### Phase 3: review of sites

Read and correct `site-registry`, `static-sites`, `wordpress-hosting` and `wordpress-hardening`.

Related backlog items: 033 (headers), 054 (`appName`), 055 (mu-plugins), 056 (page cache and PHP details), 057 (`hideUsers`), 058 (static vhosts), 053 (option gaps).

**Tests**

- `openspec validate baseline-specs --strict`: the specs keep the format.

- [x] Read each requirement against the Nix modules, `tests/eval.nix` and the site subtests of `tests/vm.nix`.
- [x] Decide whether a directory without an index answering 403 on the static hosts needs a requirement (item 058).
- [x] Decide whether the "only the site's own headers" requirement of WordPress stays until backlog item 033 is decided.
- [x] Run `scripts/check run` (the checks the changed files require, up to tier 1) and check the phase's behaviour. Fix issues if any.

### Phase 4: review of backups

Read and correct `site-backups`.

Related backlog items: 048 (run failure and inventory cache), 049 (consistency details, orphans), 035, 040.

**Tests**

- `openspec validate baseline-specs --strict`: the specs keep the format.

- [x] Read each requirement against the backup code, its unit tests and the backup subtests of `tests/vm.nix`.
- [x] Check the schedule and timers named in the spec against `nix/modules/core/backups.nix`. The meaning of an orphan is decided in backlog item 049.
- [x] Run `scripts/check run` (the checks the changed files require, up to tier 1) and check the phase's behaviour. Fix issues if any.

### Phase 5: review of operations and the glossary

Read and correct `admin-cli` and `host-contract`, and read the glossary against the final specs.

Related backlog items: 050 (admin CLI gaps), 053 (option gaps), 059 (vocabulary), 060 (cleanups).

**Tests**

- `openspec validate --all --strict`: every change and spec keeps the format.

- [x] Compare the commands of `admin-cli` with the real command set, their exit codes and messages.
- [x] In `host-contract`, check the scenarios that rest on probes and not on a VM test (missing certificate, WordPress root under a home directory, nginx not enabled) and reword or drop the weak ones.
- [x] Read the glossary once more: every term the specs use is defined, no `Avoid:` synonym appears in them.
- [x] Run `scripts/check run` (the checks the changed files require, up to tier 1) and check the phase's behaviour. Fix issues if any.

### Phase 6: small fixes in the Python code

Each fix has its own backlog item and is resolved entirely: 061 (the Python half), 065, 066, 067 and 068.

**Contracts**

```python
# worker.process: the status message of a teardown is `teardown done: N preview(s) removed`
# backup.run_site: any exception of a site's run leaves a failed run record
# client: HTTP, JSON and value errors of the GitHub deployment calls and of the numeric inputs become the client's own error; a transport failure says the host is unreachable; an `ignored` abort is reported as ignored
# muelle-backup orphan <key>: exits non-zero when the key is not an orphan
```

**Tests**

- `tests/unit/test_worker.py` and `tests/unit/test_cli.py`: the status of a teardown holds no branch name and counts the previews removed.
- `tests/unit/test_backup.py`: an unexpected error in a site's run leaves a failed record; `orphan` of a key that is not an orphan exits non-zero.
- `tests/unit/test_client.py`: a bad GitHub response body does not fail the step; a bad numeric input and a transport failure give the client's own messages; an `ignored` abort is not reported as recorded.

- [x] Write the teardown status message in `src/muelle/worker.py`, update the two tests that pin the old text, and state in `deploy-protocol` that the public status holds no branch names (item 061).
- [x] Write the run record of `run_site` in `src/muelle/backup.py` for any exception, copying the existing `HelperError` branch, with its test (item 065).
- [x] Handle the errors of the client calls in `src/muelle/client.py` as the item lists, with tests (item 066).
- [x] Make `muelle-backup orphan` exit non-zero for a key that is not an orphan, with its test, and say so in `site-backups` (item 067).
- [x] Add three tests to `tests/unit/test_backup.py` that pin what `site-backups` promises: a failed prune leaves the destination successful with its `prune_error`; the lock is taken before maintenance mode is switched on (the lock joins the event log of the order test); `make_stores` sets `BORG_PASSCOMMAND` and `BORG_RSH` for a destination with a passphrase and a key, and not the unencrypted variable.
- [x] Delete the dead code `preview.quoted`, `preview.STATES`, `jobs.JobState`, `protocol.Action`, `inventory.path` and the duplicated `SERVE_TIMEOUT` of `previewd.py` (item 068).
- [x] Run `scripts/check run` (the checks the changed files require, up to tier 1) and check the phase's behaviour. Fix issues if any.

### Phase 6b: more small fixes in the Python code

Fixes found while reviewing phases 1 and 2, each with its own backlog item and resolved entirely: 070, 071, 072, 073 and 074. The loose matching of an abort with an empty `run_url` stays in item 046: fixing it needs a protocol change.

**Contracts**

```python
# download.download: an http.client error is retried like a connection error and ends as a DownloadError
# client.run: the output `url` is written only when the job succeeded
# previewd.down: `stopped` is false when there was neither a record nor leftovers
# receive.validate: the `..` check of the artifact URL runs after decoding the percent escapes once
# receive.notice: the id is claimed by creating its job file exclusively before anything is written
```

**Tests**

- `tests/unit/test_download.py`: a truncated body is retried and ends as a `DownloadError`.
- `tests/unit/test_client.py`: a failed or timed out job leaves the output without `url`.
- `tests/unit/test_previewd.py`: `stop` of an unknown label answers `stopped: false`, of a known one `true`.
- `tests/unit/test_receive.py`: `%2e%2e` in the artifact URL is rejected; a second notice with a claimed id is rejected.

- [x] Retry and map `http.client` errors in `src/muelle/download.py`, with its test (item 070).
- [x] Write the `url` output of the client only on success, with its test, and say so in `ci-action` (item 071).
- [x] Make `stop` of the preview daemon answer `stopped: false` for a label with nothing to remove, with its test, and say so in `backup-previews` (item 072).
- [x] Decode the artifact URL once before the `..` check, with its test, and say so in `deploy-protocol` (item 073).
- [x] Claim the id of an announce or abort with an exclusive file creation, with its test (item 074).
- [x] Run `scripts/check run` (the checks the changed files require, up to tier 1) and check the phase's behaviour. Fix issues if any.

### Phase 7: small fixes in the module options

Resolves the items 054, 062, 063 and 064 entirely and the Nix half of 061.

**Contracts**

```nix
# services.muelle.wordpress.sites.<name>.appName: type [a-z_][a-z0-9_]*; the default maps `-` to `_`
# assertions: an appName that clashes with a reserved account is refused (messages name the sites)
# assertions: an executor with both a socket and an address, or an address without certificates, is refused on every host
# assertions: a static site with a domain and `acmeHost = null`, and a static domain equal to the host domain, are refused
# tmpfiles: the pending rule has an age
```

**Tests**

- `tests/eval.nix`: a hyphenated domain gives an underscored `appName` and a valid database name; a reserved `appName` is refused; an executor with a socket and an address is refused without the local agent; an `address` executor without certificates is refused; the two static configurations are refused; the pending rule carries an age.

- [x] Remove the dead `trigger-rule-mismatch-http-response-code` setting from `nix/modules/core/units.nix` and say in `deploy-protocol` that the status code of a rejection is not specified (item 061).
- [x] Restrict and default `appName` in `nix/modules/wordpress/options.nix`, add the reserved-account assertion in `nix/modules/wordpress/default.nix` and update `wordpress-hosting` (item 054).
- [x] Move the executor assertions out of `mkIf agent.enable` in `nix/modules/core/executors.nix`, copying the eval tests of `tests/eval.nix`, and drop the qualification from `backup-previews` (item 062).
- [x] Add the two static assertions in `nix/modules/static/default.nix` and `nix/modules/core/registry.nix` and update `static-sites` and `site-registry` (item 063).
- [x] Add an age to the `pending/` rule in `nix/modules/core/default.nix` (item 064).
- [x] Comment on items 045 to 060 whose findings these fixes touched, if any remain.
- [x] Run `scripts/check run` (the checks the changed files require, up to tier 1) and check the phase's behaviour. Fix issues if any.

## Next step

All phases are done. Review the change, then run `scripts/land` and archive it (the items in `backlog` close on archive).
