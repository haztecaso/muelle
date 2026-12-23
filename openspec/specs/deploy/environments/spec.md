# environments Specification

## Purpose

The slots and URLs of the environments a site deploys to (`prod`, `next`, previews), how many releases a slot keeps, and the listing that shows what is deployed and what is in progress. Which environments a site accepts and the branch policy are specified with the deploy protocol; how many previews are kept and for how long, and who can open them, with the preview environments.

## Requirements

### Requirement: Slots
The system SHALL keep each environment in its own slot: `prod`, `next`, or for a preview a slot named by 8 hex characters derived from the site, the branch and the commit.

#### Scenario: New commit, new preview
- **GIVEN** a preview of branch `feat/x` at commit A
- **WHEN** commit B of the same branch is deployed
- **THEN** it gets a different slot and a different URL, and the slot of A stays

#### Scenario: Same commit again
- **GIVEN** a preview of `feat/x` at commit A
- **WHEN** A is deployed again
- **THEN** it uses the same slot

### Requirement: Prod URL
The system SHALL report the site's configured production URL for deploys to `prod`.

#### Scenario: Prod deploy
- **GIVEN** the production URL of `site-a` is `https://site-a.test`
- **WHEN** a deploy to `prod` is accepted
- **THEN** the response URL is `https://site-a.test`

### Requirement: Next and preview URLs
The system SHALL serve `next` and each preview at `https://<slot>-<site>.<host domain>`, where the slot of next is `next`, and report that URL, unless the site has public previews, whose URLs are specified with the preview environments.

#### Scenario: Next
- **GIVEN** the site `site-a` and the host domain `muelle.test`
- **WHEN** `next` is deployed
- **THEN** its URL is `https://next-site-a.muelle.test`

#### Scenario: Preview
- **GIVEN** a preview with slot `1a2b3c4d`
- **WHEN** it is deployed
- **THEN** its URL is `https://1a2b3c4d-site-a.muelle.test`

### Requirement: Retention of releases
The system SHALL keep the newest 3 releases of each slot unless the operator sets another number, after each deploy and whenever pruning runs, and SHALL never remove the current release or the release just deployed.

#### Scenario: Fourth release
- **GIVEN** a slot with three releases
- **WHEN** a fourth is deployed
- **THEN** the oldest is removed

#### Scenario: Pruning by hand
- **GIVEN** a slot whose current release is the oldest of five
- **WHEN** the operator prunes
- **THEN** the three newest releases and the current release remain

#### Scenario: Lowered limit
- **GIVEN** the operator lowers the number of releases kept
- **WHEN** pruning next runs
- **THEN** slots above the limit are cut to it

### Requirement: Listing of deployed environments
The system SHALL serve a listing, as a web page and as `index.json`, of each CI site's deployed `next` and preview environments with branch, commit, run link, deploy time and URL, and SHALL leave out `prod` and slots that are not fully deployed.

#### Scenario: Next and previews
- **GIVEN** `next` and two previews are deployed
- **WHEN** a visitor opens the listing
- **THEN** it shows the three, `next` first and then previews newest first, grouped by site

#### Scenario: Empty
- **GIVEN** nothing is deployed to next or previews and no job is shown
- **WHEN** the listing is opened
- **THEN** it says "Nothing deployed to next or preview."

#### Scenario: Escaping
- **GIVEN** a branch name with HTML characters
- **WHEN** the listing is rendered
- **THEN** they are escaped

### Requirement: Listing of jobs in progress
The system SHALL show in the listing, above the deployed environments of a site, the newest job of each environment (of each branch for previews) that is queued or in progress for up to an hour, with "building" for an announce and "deploying" for a deploy, and SHALL make the web page reload itself every 15 seconds while any job is shown as in progress. An announce SHALL change nothing that an environment serves.

#### Scenario: Building in CI
- **GIVEN** an announce for a preview of `feat/x`
- **WHEN** the listing is opened
- **THEN** `feat/x` shows as building with a link to the workflow run, and the page reloads itself

#### Scenario: Announce of prod
- **GIVEN** `prod` serves commit A
- **WHEN** a build of B is announced
- **THEN** the listing shows it as building and `prod` still serves A

#### Scenario: Nothing pending
- **GIVEN** no job is queued or in progress
- **WHEN** the listing is opened
- **THEN** the page does not reload itself

#### Scenario: Prod jobs
- **GIVEN** a deploy to `prod` in progress
- **WHEN** the listing is opened
- **THEN** it shows as deploying even though prod is not listed

#### Scenario: Stuck job
- **GIVEN** a job still queued or in progress after more than an hour
- **WHEN** the listing is built
- **THEN** it is no longer shown

### Requirement: Listing of failed jobs
The system SHALL show in the listing, for 7 days, the newest job of an environment when it failed, with its message, including builds aborted in CI.

#### Scenario: Aborted build
- **GIVEN** an announce followed by an abort of the same workflow run
- **WHEN** the listing is opened
- **THEN** the build shows as failed

#### Scenario: Old failure
- **GIVEN** a failure older than 7 days
- **WHEN** the listing is built
- **THEN** it is not shown

### Requirement: Newer jobs replace older ones
The system SHALL show only the newest job per environment and branch, so that a deploy after a failed announce or abort removes the failure from the listing, and a teardown of a branch hides the earlier jobs of that branch.

#### Scenario: Recovery
- **GIVEN** an aborted build of `feat/x`
- **WHEN** `feat/x` is deployed successfully
- **THEN** the listing shows the preview and no failure

### Requirement: Listing in JSON
The system SHALL publish the same information as `index.json` with the generation time, the deployed `entries` and the shown `jobs`.

#### Scenario: Reading the file
- **GIVEN** a build in progress and `next` deployed
- **WHEN** `index.json` is read
- **THEN** `entries` holds next and `jobs` holds the build

### Requirement: Listing is not indexed
The system SHALL ask search engines not to index the listing, and SHALL send it with caching disabled.

#### Scenario: Headers
- **GIVEN** a visitor opens the listing
- **WHEN** the page is served
- **THEN** it carries "noindex, nofollow" and `no-store`

### Requirement: Listing reflects removals
The system SHALL refresh the listing when previews are removed by a teardown, by `muelle rm` or by pruning, so that removed previews no longer appear.

#### Scenario: After expiry
- **GIVEN** an expired preview appears in the listing
- **WHEN** pruning removes it
- **THEN** it is gone from the listing

#### Scenario: After teardown
- **GIVEN** a preview shown in the listing
- **WHEN** its teardown job reaches success
- **THEN** the listing and its JSON file no longer contain it
