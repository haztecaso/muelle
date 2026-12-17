+++
title = "Show in progress preview status"
type = "idea"
origin = "manual"
created = 2026-11-04
github = 10
prs = [
    34,
]
closed = "implemented"
closed_at = 2026-11-04
+++

We could add functionality to show the deploy workflows that are currently running and not yet available but will be soon. This could be shown in the web interface that shows the list of previews.

In this way we can check progress, and have a link to the action status page in github.
When the action finishes, the index would be updated. If the action fails, we could leave the failed status in the index page.

This should work in the same way for all envs: prod, next and per-branch

## Comments

### 2026-11-04T22:30:44Z

Groundwork from PR #32: each job now has `<stateDir>/jobs/<id>.json` with `site`, `action`, `env`, `branch`, `sha` and `url`, written by `muelle-receive` when the request is queued (and by host actions from the `muelle` CLI). Together with the existing status file (`state: queued|in_progress|success|failure`, `message`, `updated`) that is everything the listing needs for an in-progress section:

- `index.collect` could add the jobs whose status is `queued`/`in_progress` (and recently `failure`, as proposed here), joined with their job file. `cli.jobs` already does this join, so the logic can move to a shared helper.
- The listing is gated (`indexVhost`) and may show branch names, so it can show these. The job file is deliberately not served under `/status/`.
- **Refresh**: the worker already rewrites the index after success; it would also need to call `index.write` when a job is queued (in `receive.handle`, or first thing in the worker) and on failure (`process_spooled`), under the `index` lock.
- **Link to the GitHub run**: not stored yet. `muelle-client` knows `GITHUB_RUN_ID`/`GITHUB_SERVER_URL`/`GITHUB_REPOSITORY`. Adding a `run_url` payload field (validated against `https://github.com/<repo>/actions/runs/<digits>`) and storing it in the job file would let the listing link to it. That's an additive payload field, so it should not need a protocol bump if the host treats it as optional.
- `muelle jobs [<site>]` gives the same view on the host today.
