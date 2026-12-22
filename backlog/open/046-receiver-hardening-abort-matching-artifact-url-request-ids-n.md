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
- **`%2e%2e` passes the `..` check** (`receive.py:131`, `196-199`): the artifact URL charset allows `%`, `?`, `&`, `=`, and the URL carries the bearer token. Reject `%` and the query string, or decode before the check.
- **Request id too long for long site names** (`client.py:175`, `receive.py:126`): id is `run-attempt-site-ts-nonce` and limited to 96 characters; a site name of about 60 characters is rejected with "invalid id" on every request. Hash or truncate the site part, or lift the limit.
- **`notice()` id gate is check-then-write** (`receive.py:221-240`), unlike `save_pending()` (O_EXCL): two concurrent announces with one id can both pass. Create the job file with O_EXCL first.
- **Teardown ignores `envs`** (`receive.py:202-205`): a prod-only site accepts teardowns. Check `"preview" in ci.envs` or state it in the spec.
- **Every rejection is HTTP 500**: consider a thin wrapper that answers 4xx for rejections. The dead `trigger-rule-mismatch-http-response-code` setting and the branch in the teardown status moved to [[061]].
- `run_url` host is hard-wired to github.com (`receive.py:179`, `client.py:71`) while `artifactUrlBase` is configurable: derive both from one setting or document GHES as unsupported.

Related: [[043]].
