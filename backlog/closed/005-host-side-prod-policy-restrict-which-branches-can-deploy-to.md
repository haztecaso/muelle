+++
title = "Host-side prod policy: restrict which branches can deploy to prod/next"
type = "idea"
origin = "manual"
created = 2026-11-04
labels = [
    "enhancement",
]
github = 15
prs = [
    28,
]
closed = "implemented"
closed_at = 2026-11-04
+++

Today the client picks `env` and the host only checks it against `sites.<name>.envs`. Any request with a valid signature can deploy any branch to prod. The README states that the NixOS module is the only authority on what can be deployed; which branches may reach prod should be part of that.

## Proposal

Per-site options, enforced in `muelle-receive` validation:

```nix
sites.mysite = {
  prodBranches = [ "main" ];   # default: [ ] = any (current behaviour)? or [ "main" ]?
  nextBranches = [ "next" ];
};
```

Requests for `prod` / `next` from other branches are rejected. Globs or regexes (`release/*`) could come later.

## Trust

The branch comes from the payload, so with HMAC it is only as trustworthy as the secret: this limits mistakes (wrong workflow expression, a feature branch deploying to prod) more than a leaked secret. With OIDC ([[002]]) the `ref` claim is signed by GitHub and the policy becomes a real security boundary. It also applies to `promote` / `rollback` ([[003]]).

## Open questions

- Default: keep current behaviour (no restriction) or default to `[ "main" ]`?
- Also allow restricting by GitHub environment / workflow file once OIDC claims are available.

## Comments

### 2026-11-04T15:58:12Z

A middle step that makes the branch trustworthy today, without waiting for OIDC ([[002]]):

The payload already carries the job's `GITHUB_TOKEN`, and the artifact is identified by id. Before downloading, the worker (or `muelle-receive`) can fetch the artifact metadata:

```
GET /repos/{repo}/actions/artifacts/{artifact_id}
```

Its `workflow_run` object (`head_branch`, `head_sha`, `head_repository_id`, `repository_id`) is set by GitHub, not by the payload. Reject unless:

- `workflow_run.head_branch == branch` and `workflow_run.head_sha == sha`;
- `workflow_run.head_repository_id == workflow_run.repository_id` (otherwise a `pull_request` run from a fork's `main` would read as `main`), ideally pinned to a `repoId` in the site config.

With that, `prodBranches` / `nextBranches` become a real boundary even with HMAC: a feature branch's workflow can only produce artifacts attested as that branch, and a leaked secret alone only lets someone redeploy builds that already exist for an allowed branch, not their own content.

Prerequisite: accept only artifact URLs of the exact form `<artifactUrlBase>/<repo>/actions/artifacts/<id>/zip` (today `_ARTIFACT_URL` allows `?`, `&` and `%`, so e.g. `%2e%2e` gets past the `..` check), and parse the id from it.

On the default: I'd go with `prodBranches = [ "main" ]`. Today a push to any branch with a workflow that sets `environment: prod` deploys to prod, since repository secrets are readable from every branch.

Until this lands, a docs-only mitigation: store the prod `MUELLE_SECRET` as a GitHub Environment secret on an environment restricted to protected `main` (with separate per-env secrets on the host, or one secret per site and the prod one only in that environment).
