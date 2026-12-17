+++
title = "Authenticate deploys with GitHub OIDC instead of HMAC secrets"
type = "idea"
origin = "manual"
created = 2026-11-04
labels = [
    "enhancement",
]
github = 12
+++

Replace (or complement) the per-site HMAC secret with GitHub Actions OIDC tokens.

## Idea

The workflow requests an OIDC `id-token` (`permissions: id-token: write`) with a muelle-specific audience and sends it with the request. The host verifies the JWT against GitHub's JWKS and checks its claims against the Nix site table:

- `aud` matches the host (e.g. `services.muelle.domain`)
- `repository` (and ideally `repository_id`) matches `sites.<name>.repo`
- `ref` / `environment` / `job_workflow_ref` match what the site allows
- `exp` / `iat` replace the `ts` + `maxSkew` replay window (keep the `id` single-use check)

## Why

- No long-lived shared secret: nothing to generate, store in agenix, copy into GitHub secrets or rotate. `secretFile` becomes optional.
- Claims are signed by GitHub, so the host can trust the branch/ref instead of taking it from the payload. This is what makes a host-side prod policy enforceable ([[005]]) and safer rollback/promote actions.
- A leaked `MUELLE_SECRET` today lets anyone deploy any allowed env of that site.

## Open questions

- RS256 verification needs a Python dependency (`cryptography` or `pyjwt`), and the package currently has no runtime dependencies. This constraint is expected to go: the maintainer plans to accept Python dependencies when the web UI lands ([[020]], whose stack decision is where the policy changes; `AGENTS.md` and the "no runtime dependencies" notes in the docs would be updated then). Once that is decided, this is no longer a blocker, only a packaging question. Note that only the host side needs it (`muelle-receive`): the client would request the OIDC token from `ACTIONS_ID_TOKEN_REQUEST_URL` with the standard library, so the action stays dependency-free and still runs straight from the checkout.
- JWKS fetching/caching on the host (and outbound access from the sandbox).
- Keep HMAC as a fallback (non-GitHub CI, `muelle-client` outside Actions)? Per-site `auth = "oidc" | "hmac"`?
- The `webhook` trigger rule currently does the HMAC check; with OIDC the check moves into `muelle-receive`.
- Protocol bump (`protocol: 2`) and a major version of the action.


## Interim step, without OIDC (additive, fits a minor)

The branch-trust part can be had earlier and without a protocol change: the host checks the artifact's `workflow_run.head_branch` and `head_sha` through the GitHub API, with the token the payload already carries (the host already talks to the GitHub API to download the artifact), and rejects a payload whose `branch`/`sha` do not match. Details in [[005]] (comment of 2026-11-04T15:58:12Z). [[005]] closed with `prodBranches` (a guard against mistakes), which is not this check, and it is not implemented. Both steps can coexist: this one makes the claimed branch unforgeable by anyone who only holds the HMAC secret; OIDC then also removes the secret.

Order proposed: the interim check first (any minor), OIDC with v5 (or earlier in a minor with HMAC kept next to it, see below).

## Release impact (roadmap [[032]])

Changes the protocol and the action inputs, so it is the one major that affects site repos. Ideally released together with v5 (see "Versioning and releases" in [[032]]); if done earlier, keep HMAC working alongside OIDC in a minor and remove it in the next major.

## Comments

### 2026-11-04T15:58:22Z

Interim option for the branch-trust part, without OIDC: verify the artifact's `workflow_run.head_branch` / `head_sha` through the GitHub API with the token the payload already carries (details in [[005]] (comment of 2026-11-04T15:58:12Z)).

Note that OIDC replaces the HMAC secret but not the `GITHUB_TOKEN` in the payload: the host still needs it to download the artifact, so the token-in-transit concerns ([[009]]) stay.
