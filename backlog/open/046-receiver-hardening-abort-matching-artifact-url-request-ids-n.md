+++
title = "Receiver hardening: abort matching, artifact URL, request ids, notice race, error codes, branch in status"
type = "bug"
origin = "explore"
created = 2026-12-17
labels = []
prs = []
+++

Found while checking the specs against the code. Capabilities: `deploy/deploy-protocol`, `deploy/environments`, `operations/host-contract`. Not promised by the specs until fixed or decided.

- **Loose abort matching with an empty `run_url`** (`src/muelle/receive.py:231-233`): `"" == ""` matches, so where the client sends no run URL (not github.com) an abort of any run of the same commit fails the newest announce of another run. Require a non-empty `run_url`, or carry a client run id in the payload.
- **Request id too long for long site names** (`client.py:175`, `receive.py:126`): id is `run-attempt-site-ts-nonce` and limited to 96 characters; a site name of about 60 characters is rejected with "invalid id" on every request. Hash or truncate the site part, or lift the limit.
- **Teardown ignores `envs`** (`receive.py:202-205`): a prod-only site accepts teardowns. Check `"preview" in ci.envs` or state it in the spec.
- **Every rejection is HTTP 500**: consider a thin wrapper that answers 4xx for rejections. The dead `trigger-rule-mismatch-http-response-code` setting and the branch in the teardown status moved to [[061]].
- `run_url` host is hard-wired to github.com (`receive.py:179`, `client.py:71`) while `artifactUrlBase` is configurable: derive both from one setting or document GHES as unsupported. From the CI action side (merged here from [[047]]): the artifact URL is built from `GITHUB_API_URL` and the run URL is empty off github.com, while the host's artifact prefix defaults to api.github.com. One decision covers all three: is GHES supported?
- **Teardown never marks the preview's GitHub environment inactive** (CI action, `deploy/ci-action`; merged from [[047]]): decide whether it should.

The percent-encoded dot segments moved to [[073]] and the id gate of announce and abort to [[074]]. Related: [[043]].

## Comments

### 2026-12-23T00:44:25Z

Decided while planning the phase 6b of `baseline-specs`: the loose abort matching with an empty `run_url` stays as it is. Requiring a non-empty `run_url` would make every abort a no-op where the client sends none (not github.com), so the announce of a failed build would stay "building" until the listing hides it; the real fix needs a client run id in the payload, a protocol change.

### 2026-12-23T00:59:43Z

The dead `trigger-rule-mismatch-http-response-code` was removed (item 061); the status code of a rejection stays unspecified and a thin wrapper that answers 4xx remains open here.

### 2026-12-23T01:11:12Z

Found verifying `baseline-specs`: an announce or abort claims its id through its job file while a deploy or teardown claims it through its pending file, so a concurrent deploy and announce with one id can both pass. Claim every id through one file.
