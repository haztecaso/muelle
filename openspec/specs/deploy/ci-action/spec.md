# ci-action Specification

## Purpose

What the CI action does in a workflow: it asks the host to deploy, tear down, announce or abort, follows the job to its end, reports it as a GitHub Deployment and fails the step cleanly when something goes wrong. The rules the host applies to what the action sends are in the deploy protocol.

## Requirements

### Requirement: Required inputs
The system SHALL require the endpoint, the site and the secret, and SHALL fail the step with an error message when one is missing.

#### Scenario: Missing secret
- **GIVEN** a workflow step without a secret
- **WHEN** it runs
- **THEN** it fails with an error saying the secret is required and sends nothing

#### Scenario: Timeout that is not a number
- **GIVEN** `timeout-seconds: soon`
- **WHEN** the step runs
- **THEN** it fails with an error saying the timeout must be a number and sends nothing

### Requirement: Action choice
The system SHALL perform `deploy` when the `action` input is empty or `deploy`, perform `teardown`, `announce` or `abort` when asked, and SHALL fail with "invalid action" for any other value.

#### Scenario: Default action
- **GIVEN** a step without an `action` input
- **WHEN** it runs
- **THEN** it asks for a deploy

#### Scenario: Unknown action
- **GIVEN** `action: explode`
- **WHEN** the step runs
- **THEN** it fails with "invalid action 'explode'"

### Requirement: Environment default
The system SHALL send the value of the `environment` input, or `preview` when it is empty, for a deploy, announce or abort, and SHALL always send `preview` for a teardown. The host decides which environments it accepts.

#### Scenario: No environment given
- **GIVEN** a deploy step without `environment`
- **WHEN** it runs
- **THEN** the payload names `preview`

#### Scenario: Teardown ignores the input
- **GIVEN** a teardown step whose `environment` input is `prod`
- **WHEN** it runs
- **THEN** the payload names `preview`

### Requirement: Branch and commit
The system SHALL send the branch given in the `branch` input, else the deleted branch of a `delete` event, else the pull request's head branch, else the branch of the triggering ref, without a leading `refs/heads/`, and SHALL send the head commit of a pull request or else the commit of the workflow run; it fails with "cannot determine branch" when it finds no branch.

#### Scenario: Branch from the pull request
- **GIVEN** a pull request workflow
- **WHEN** the step runs without a `branch` input
- **THEN** the payload carries the head branch and head commit of the pull request

#### Scenario: Teardown after a branch is deleted
- **GIVEN** a `delete` event for `feat/x`
- **WHEN** a teardown step runs
- **THEN** the payload carries branch `feat/x`

#### Scenario: No commit
- **GIVEN** an action other than teardown and a missing or malformed commit
- **WHEN** the step runs
- **THEN** it fails with "invalid or missing commit sha"

### Requirement: Deploy needs an artifact and its digest
The system SHALL require, for a deploy, the `artifact-id` of the artifact the workflow uploaded and its digest, SHALL accept a digest prefixed with `sha256:`, and SHALL send as `artifact_url` the download URL of that artifact in the workflow's repository.

#### Scenario: Artifact id
- **GIVEN** an artifact id and its digest
- **WHEN** a deploy step runs
- **THEN** the payload's `artifact_url` is the download URL of that artifact in the workflow's repository

#### Scenario: Missing digest
- **GIVEN** a deploy step without a digest
- **WHEN** it runs
- **THEN** it fails with "MUELLE_SHA256 is required for deploy"

### Requirement: Signed payload
The system SHALL send the payload as JSON in a POST to `<endpoint>/hooks/<site>` with the `X-Muelle-Signature` header computed with the secret, and with a fresh id and the current time in every request.

#### Scenario: Two steps of one run
- **GIVEN** two steps of the same workflow run
- **WHEN** both send a request
- **THEN** their ids differ

### Requirement: Payload per action
The system SHALL send for a deploy the site, environment, branch, commit, digest, artifact URL, the token for downloading the artifact and the run URL; for a teardown only the site, the branch and the preview environment; and for an announce or abort the site, environment, branch, commit and run URL, each with the protocol version, id, action and time.

#### Scenario: Teardown payload
- **GIVEN** a teardown step
- **WHEN** it sends its request
- **THEN** the payload has no commit, digest, artifact URL or token

### Requirement: Run URL only for github.com
The system SHALL send the URL of the workflow run only when the workflow runs on github.com, and an empty one otherwise.

#### Scenario: Other GitHub server
- **GIVEN** a workflow running on a GitHub server other than github.com
- **WHEN** it sends a payload
- **THEN** `run_url` is empty

### Requirement: Endpoints must be https
The system SHALL refuse an endpoint that is not `https://`, except `http://` to `localhost`, `127.0.0.1` or `::1`, before sending anything, because the payload carries the artifact token.

#### Scenario: Plain http to a remote host
- **GIVEN** the endpoint `http://muelle.example.test`
- **WHEN** the step runs
- **THEN** it fails saying the endpoint must use https and nothing is sent

#### Scenario: Loopback
- **GIVEN** the endpoint `http://127.0.0.1:9077`
- **WHEN** the step runs
- **THEN** it is accepted

#### Scenario: Other scheme
- **GIVEN** the endpoint `ftp://muelle.example.test`
- **WHEN** the step runs
- **THEN** it fails saying the endpoint must be an https URL

### Requirement: Waiting for the job
The system SHALL, after an accepted deploy or teardown, poll the job's status every 3 seconds until it is `success` or `failure`, or until the timeout (600 seconds unless `timeout-seconds` says otherwise) ends, and SHALL keep waiting when a poll fails or returns invalid JSON.

#### Scenario: Timeout
- **GIVEN** a job that stays `in_progress`
- **WHEN** the timeout passes
- **THEN** the step fails with an error that names the state `timeout`

#### Scenario: Garbage in the status
- **GIVEN** the status endpoint returns invalid JSON once
- **WHEN** the step polls
- **THEN** it keeps waiting

### Requirement: Failing cleanly
The system SHALL end the step with an error annotation and a failing exit when the host rejects the request (showing the HTTP status and the start of the reason), when the job fails (showing its message), or when it times out.

#### Scenario: Rejected request
- **GIVEN** the host answers an error
- **WHEN** the step has sent its request
- **THEN** it prints "muelle rejected the request" with the status code and reason and fails

#### Scenario: Host unreachable
- **GIVEN** the host cannot be reached or breaks the HTTP exchange
- **WHEN** a deploy or teardown step runs
- **THEN** it prints an error that says the host cannot be reached, with the cause, and fails

#### Scenario: Failed job
- **GIVEN** the job ends with status `failure`
- **WHEN** the step sees it
- **THEN** it fails and prints the job's message

#### Scenario: Wrong secret
- **GIVEN** the secret is not the host's
- **WHEN** the step runs
- **THEN** it fails

### Requirement: Url output
The system SHALL set the `url` output to the URL in the final status of a successful job and set no output when the job fails or times out, and SHALL add a line with it to the step summary when a deploy succeeds.

#### Scenario: Preview deployed
- **GIVEN** a successful deploy to a preview
- **WHEN** the step ends
- **THEN** `url` is the preview's URL

#### Scenario: Teardown
- **GIVEN** a successful teardown
- **WHEN** the step ends
- **THEN** `url` is empty

#### Scenario: Failed job
- **GIVEN** a job that ends in failure or times out
- **WHEN** the step ends
- **THEN** no `url` output is set

### Requirement: GitHub Deployment state
The system SHALL, for a deploy and unless `deployments` is `false`, create a GitHub Deployment for the commit before sending the request, mark it in progress, and then mark it success with the environment URL or failure; `prod` maps to the `production` environment, `next` to `next` and a preview to the transient environment `preview/<branch>`. It SHALL create none for a teardown, announce or abort.

#### Scenario: Successful preview
- **GIVEN** a deploy of `feat/x` to a preview
- **WHEN** it succeeds
- **THEN** a transient deployment in `preview/feat/x` ends as success with the preview URL

#### Scenario: Deployments switched off
- **GIVEN** `deployments: false`
- **WHEN** a deploy runs
- **THEN** the step makes no call to the GitHub API

#### Scenario: Rejected request
- **GIVEN** the host rejects the request
- **WHEN** the step fails
- **THEN** the deployment is marked failure

### Requirement: GitHub Deployment reporting is best effort
The system SHALL only warn, and keep going, when a call to the GitHub API for deployments fails with a network error, an HTTP error status or an answer that is not a JSON object.

#### Scenario: GitHub API error
- **GIVEN** the GitHub API answers an error status
- **WHEN** the step runs
- **THEN** it prints a warning and the deploy still proceeds

#### Scenario: GitHub answers something that is not a JSON object
- **GIVEN** the GitHub API answers with a body that is not a JSON object, or breaks the HTTP exchange
- **WHEN** the step reports the deployment
- **THEN** it prints a warning and the deploy still proceeds

### Requirement: Announce and abort do not wait
The system SHALL send an announce or abort without waiting for any job, and SHALL only print a warning, leaving the step successful, when the host cannot be reached or rejects it.

#### Scenario: Announce recorded
- **GIVEN** a reachable host
- **WHEN** an announce step runs
- **THEN** it prints "muelle: announce recorded"

#### Scenario: Host unreachable
- **GIVEN** the host cannot be reached
- **WHEN** an abort step runs
- **THEN** it prints a warning "muelle abort not recorded" and the step succeeds

#### Scenario: Abort that matches no announce
- **GIVEN** the host answers that the abort is `ignored`
- **WHEN** an abort step runs
- **THEN** it prints "muelle: abort ignored" and not "recorded", and the step succeeds

#### Scenario: Rejected announce
- **GIVEN** the secret is wrong
- **WHEN** an announce step runs
- **THEN** it prints a warning and the step succeeds
