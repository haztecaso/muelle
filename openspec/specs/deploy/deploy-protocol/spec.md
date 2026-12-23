# deploy-protocol Specification

## Purpose

The payload that the CI action sends to the receiver, how the receiver validates it, what it answers, and how a job's status can be read. This spec owns the rules that decide whether a request is accepted: signature, field formats, clock skew, one use per id, allowed environments and the branch policy for `prod`, and what an abort may fail.

## Requirements

### Requirement: Signed requests only
The system SHALL accept only a POST to `/hooks/<site>` whose `X-Muelle-Signature` header is the HMAC-SHA256 of the raw body under the secret of that site, and SHALL refuse any other request without creating a job. The HTTP status code of a refusal is not specified.

#### Scenario: Wrong secret
- **GIVEN** the site `site-a` has a secret
- **WHEN** a request to its hook is signed with a different secret
- **THEN** it is refused and no job is created

#### Scenario: Secret of another site
- **GIVEN** two sites with different secrets
- **WHEN** a request to the hook of one is signed with the secret of the other
- **THEN** it is refused

### Requirement: Payload is a JSON object
The system SHALL reject a body that is not a JSON object with the reason "payload is not a JSON object".

#### Scenario: Invalid JSON
- **GIVEN** a correctly signed body that is not JSON
- **WHEN** it is received
- **THEN** it is rejected with "payload is not a JSON object"

### Requirement: Site must match the hook
The system SHALL reject a payload whose `site` differs from the site of the hook it was posted to, with the reason "site does not match hook".

#### Scenario: Site of another hook
- **GIVEN** a payload for `site-b` posted to the hook of `site-a`
- **WHEN** it is received
- **THEN** it is rejected with "site does not match hook"

### Requirement: Field formats
The system SHALL reject a payload whose `id` is not 8 to 96 characters of letters, digits and `-`, whose `ts` is not 9 to 11 digits, whose `branch` is not 1 to 200 characters of letters, digits and `._/-` or contains `..`, or whose `sha` is not 40 lowercase hex characters, naming the invalid field.

#### Scenario: Short id
- **GIVEN** a payload with id `short`
- **WHEN** it is received
- **THEN** it is rejected with "invalid id"

#### Scenario: Branch with a double dot
- **GIVEN** a payload with branch `a..b`
- **WHEN** it is received
- **THEN** it is rejected with "invalid branch"

#### Scenario: Branch with a trailing newline or a space
- **GIVEN** a payload with branch `main` followed by a newline, or `x y`
- **WHEN** it is received
- **THEN** it is rejected with "invalid branch"

### Requirement: Clock skew
The system SHALL reject a payload whose `ts` differs from the host's clock by more than the allowed skew (300 seconds unless the operator changes it), in either direction.

#### Scenario: Stale request
- **GIVEN** a payload whose `ts` is 301 seconds in the past
- **WHEN** it is received
- **THEN** it is rejected with "stale or future request"

#### Scenario: Future request
- **GIVEN** a payload whose `ts` is 301 seconds ahead
- **WHEN** it is received
- **THEN** it is rejected with "stale or future request"

### Requirement: Each id is accepted once
The system SHALL accept each payload id only once, whatever its action, and reject a repeated id with "id already used".

#### Scenario: Replay of a deploy
- **GIVEN** a deploy with a given id was accepted
- **WHEN** a request with the same id is received
- **THEN** it is rejected with "id already used"

#### Scenario: Rejected request does not use up the id
- **GIVEN** a request was rejected by validation
- **WHEN** a corrected request with the same id is received
- **THEN** it is accepted

### Requirement: Allowed actions
The system SHALL accept the actions `deploy`, `teardown`, `announce` and `abort`, and reject any other with "invalid action".

#### Scenario: Unknown action
- **GIVEN** a payload with action `explode`
- **WHEN** it is received
- **THEN** it is rejected with "invalid action"

### Requirement: Environment must exist and be allowed
The system SHALL reject a deploy, announce or abort whose `env` is not `prod`, `next` or `preview` ("invalid env"), or is not one of the environments the site may deploy to, which are all three unless the operator restricts the list.

#### Scenario: Unknown environment
- **GIVEN** a payload with env `staging`
- **WHEN** it is received
- **THEN** it is rejected with "invalid env"

#### Scenario: Environment the site does not have
- **GIVEN** a site restricted to `prod`
- **WHEN** a payload deploys to `preview`
- **THEN** it is rejected with "env 'preview' not allowed for site 'site-a'"

### Requirement: Branch policy for prod
The system SHALL reject a deploy, announce or abort for `prod` from a branch that is not a prod branch of the site, naming the allowed branches. By default the only prod branch is `main`, and the operator can list others or allow every branch. Other environments accept any branch.

#### Scenario: Feature branch to prod
- **GIVEN** the default branch policy
- **WHEN** a payload sends branch `feat/x` to `prod`
- **THEN** it is rejected with "branch 'feat/x' may not deploy to prod (allowed: main)"

#### Scenario: Several prod branches
- **GIVEN** prod branches `main` and `release`
- **WHEN** a payload sends `release` to `prod`
- **THEN** it is accepted, and `releases` is rejected

#### Scenario: No branch policy
- **GIVEN** the operator allows every branch
- **WHEN** a payload sends `feat/x` to `prod`
- **THEN** it is accepted

#### Scenario: Other environments are not restricted
- **GIVEN** the default branch policy
- **WHEN** `feat/x` deploys to `next`
- **THEN** it is accepted

### Requirement: Deploy carries a checked artifact
The system SHALL reject a deploy whose `sha256` is not 64 lowercase hex characters ("invalid sha256"), or whose `artifact_url` does not start with the artifact location of the site's own repository (by default `https://api.github.com/repos/<owner>/<repo>/`, a prefix the operator can change), uses characters outside a restricted URL character set, or contains `..` (also written as percent escapes).

#### Scenario: Artifact of another repository
- **GIVEN** the site belongs to repository `owner/demo`
- **WHEN** `artifact_url` points under `owner/other`
- **THEN** it is rejected with "artifact_url not allowed"

#### Scenario: Path traversal in the URL
- **GIVEN** a payload whose `artifact_url` contains `/../`
- **WHEN** it is received
- **THEN** it is rejected with "invalid artifact_url"

#### Scenario: Percent-encoded path traversal
- **GIVEN** a payload whose `artifact_url` contains `%2e%2e` or `%2E%2E` under the allowed prefix
- **WHEN** it is received
- **THEN** it is rejected with "invalid artifact_url"

#### Scenario: Bad digest
- **GIVEN** a payload whose `sha256` has 63 characters
- **WHEN** it is received
- **THEN** it is rejected with "invalid sha256"

### Requirement: Run URL is optional and restricted
The system SHALL accept an empty or missing `run_url`, and otherwise only accept `https://github.com/<repo>/actions/runs/<digits>` for the site's own repository, rejecting any other value with "invalid run_url".

#### Scenario: Run of another repository
- **GIVEN** the site belongs to `owner/demo`
- **WHEN** `run_url` points at a run of `other/demo`
- **THEN** it is rejected with "invalid run_url"

#### Scenario: Run URL with a suffix
- **GIVEN** a `run_url` ending in `/attempts/2`
- **WHEN** it is received
- **THEN** it is rejected with "invalid run_url"

### Requirement: Teardown only for previews
The system SHALL accept a teardown only with `env` set to `preview`, and SHALL NOT require an artifact or a commit for it.

#### Scenario: Teardown of next
- **GIVEN** a payload with action `teardown` and env `next`
- **WHEN** it is received
- **THEN** it is rejected with "teardown only applies to previews"

#### Scenario: Valid teardown
- **GIVEN** a payload with action `teardown`, env `preview` and a branch
- **WHEN** it is received
- **THEN** it is accepted

### Requirement: Protocol versions
The system SHALL treat a payload without a `protocol` as protocol 1, accept protocol 1, and reject any other protocol with a message that names the protocol the host speaks.

#### Scenario: Missing protocol
- **GIVEN** a payload without `protocol`
- **WHEN** it is received
- **THEN** it is handled as protocol 1

#### Scenario: Future protocol
- **GIVEN** a payload with `protocol` 2
- **WHEN** it is received
- **THEN** it is rejected with "unsupported protocol '2' (this host speaks 1)"

### Requirement: Response to an accepted deploy or teardown
The system SHALL answer an accepted deploy or teardown with HTTP 200 and a JSON object holding `id`, `state` (`queued`), `url` (the URL the environment will have, empty for a teardown) and `status_url`, and SHALL do so without waiting for the job to finish.

#### Scenario: Deploy queued
- **GIVEN** a valid deploy to `next`
- **WHEN** it is received
- **THEN** the response is 200 with state `queued`, the URL of next and a `status_url` ending in `/status/<id>`, and the job has status `queued`

#### Scenario: Teardown queued
- **GIVEN** a valid teardown
- **WHEN** it is received
- **THEN** the response is 200 with state `queued` and an empty `url`

### Requirement: Announce and abort
The system SHALL answer an announce with `state` `queued` and an abort that fails an announce with `state` `failure`, in a JSON object with `id`, `state` and `url`, starting no worker for either. An abort SHALL fail only the announce of the same commit and run URL that is still the newest job of its environment and branch; any other abort SHALL be answered with `state` `ignored`, record nothing and leave its id unused.

#### Scenario: Abort of an announce
- **GIVEN** an announce of a run is the newest job of its branch
- **WHEN** an abort with the same commit and run URL is received
- **THEN** the response has state `failure` and the announce is shown as failed

#### Scenario: Abort after a deploy reached the host
- **GIVEN** a deploy of the same run was already accepted
- **WHEN** an abort is received
- **THEN** the response has state `ignored` and the deploy's status is unchanged

#### Scenario: Abort of an older run
- **GIVEN** a newer announce of another run exists
- **WHEN** the abort of an older run arrives
- **THEN** the response has state `ignored` and the newer announce stays as it is

### Requirement: Rejections are explained
The system SHALL answer every rejected request with an HTTP failure whose body says why (`muelle: <reason>`), and SHALL NOT create a job for it.

#### Scenario: Rejected deploy
- **GIVEN** a payload with a stale `ts`
- **WHEN** it is received
- **THEN** the answer is an HTTP failure whose body contains "stale or future request" and no status exists for its id

### Requirement: Request size and rate
The system SHALL refuse a request body larger than 64 KiB, and SHALL limit the requests to the hooks per client address to the operator's rate (20 per minute with a burst of 5 unless changed), refusing the excess.

#### Scenario: Oversized body
- **GIVEN** a body of more than 64 KiB
- **WHEN** it is posted to a hook
- **THEN** it is refused by the host's web server

#### Scenario: Too many requests
- **GIVEN** more requests from one address than the rate and burst allow
- **WHEN** they arrive
- **THEN** the web server refuses the excess

### Requirement: Status endpoint
The system SHALL serve the status of a job at `GET /status/<id>` as JSON with `id`, `state` (`queued`, `in_progress`, `success` or `failure`), `message`, `url` and `updated`, without caching and without the secret, and SHALL serve it only for ids of letters, digits and `-`. The status is public, so it names no branch: the message of a teardown says how many previews it removed.

#### Scenario: Following a deploy
- **GIVEN** a deploy was accepted
- **WHEN** its status is read repeatedly
- **THEN** it goes from `queued` through `in_progress` to `success` or `failure`, with a message at each step

#### Scenario: Teardown
- **GIVEN** a teardown of branch `feat/x` that removed one preview
- **WHEN** its status is read
- **THEN** the message is `teardown done: 1 preview(s) removed` and the branch name appears nowhere in it

#### Scenario: Unknown id
- **GIVEN** no job has the id
- **WHEN** `/status/<id>` is requested
- **THEN** the answer is 404

#### Scenario: Id with other characters
- **GIVEN** an id containing characters other than letters, digits and `-`
- **WHEN** `/status/<id>` is requested
- **THEN** the status endpoint does not answer it
