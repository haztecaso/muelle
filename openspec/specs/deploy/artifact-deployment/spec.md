# artifact-deployment Specification

## Purpose

What the host does with an accepted deploy or teardown job: it fetches and checks the artifact, installs it as a release, switches the current release, removes previews of a branch and reports every step in the job's status. How many releases and previews are kept, and for how long, is specified with the environments and previews.

## Requirements

### Requirement: Status follows the job
The system SHALL move a deploy job's status from `queued` to `in_progress` (with the messages "downloading" and "extracting") and then to `success` with the message "deployed <commit>", or to `failure` with a message starting "failed:".

#### Scenario: Successful deploy
- **GIVEN** a queued deploy
- **WHEN** the host processes it
- **THEN** its status goes through "downloading" and "extracting" and ends as `success` with the URL of the environment

#### Scenario: Failed deploy
- **GIVEN** a deploy whose digest does not match
- **WHEN** the host processes it
- **THEN** the status ends as `failure` with a message starting "failed:" and the environment's URL

### Requirement: Artifact download
The system SHALL download the artifact from the payload's URL, sending the payload's token as a bearer token only to that URL and not to its redirects, and SHALL fail the job with "download failed" and the HTTP status or the reason when it cannot.

#### Scenario: Redirect to blob storage
- **GIVEN** the artifact URL redirects to another host
- **WHEN** the host downloads it
- **THEN** the token is not sent to the redirect target

#### Scenario: Client error
- **GIVEN** the artifact URL answers HTTP 404
- **WHEN** the host downloads it
- **THEN** the job fails with "download failed: HTTP 404" without retrying

### Requirement: Download retries
The system SHALL retry a download up to two more times, after one and then two seconds, when the artifact host answers a server error or the connection fails.

#### Scenario: Transient server error
- **GIVEN** the artifact host answers HTTP 503 once and then the artifact
- **WHEN** the host downloads it
- **THEN** the job succeeds

#### Scenario: Persistent server error
- **GIVEN** the artifact host answers HTTP 503 every time
- **WHEN** the host downloads it
- **THEN** the job fails with "download failed" after three attempts

### Requirement: No downgrade from https
The system SHALL refuse a redirect from an `https://` artifact URL to a URL that is not `https://`.

#### Scenario: Redirect to http
- **GIVEN** an https artifact URL that redirects to an http URL
- **WHEN** the host downloads it
- **THEN** the job fails saying it refuses the redirect

### Requirement: Download size limit
The system SHALL fail a job whose artifact is larger than the limit (200 MiB unless the operator changes it) with "artifact larger than <limit> bytes".

#### Scenario: Oversized artifact
- **GIVEN** an artifact larger than the limit
- **WHEN** the host downloads it
- **THEN** the job fails and no release is created

### Requirement: Digest check
The system SHALL fail the job with "sha256 mismatch" when the SHA-256 of the downloaded artifact differs from the payload's, and SHALL NOT extract it.

#### Scenario: Junk artifact
- **GIVEN** `prod` serves commit A and a payload for commit B has digest `0000...`
- **WHEN** the artifact is downloaded
- **THEN** the job fails with "sha256 mismatch" and `prod` still serves A

### Requirement: Accepted archive formats
The system SHALL accept zip archives and tar archives (plain or compressed), and fail the job with "unknown artifact format" for anything else.

#### Scenario: Tarball
- **GIVEN** a gzip-compressed tar artifact
- **WHEN** it is deployed
- **THEN** its files are served

#### Scenario: Not an archive
- **GIVEN** an artifact that is neither zip nor tar
- **WHEN** it is deployed
- **THEN** the job fails with "unknown artifact format (expected zip or tar)"

### Requirement: Only plain files and directories
The system SHALL fail the job with "archive contains non-regular files" when the archive holds symlinks, hard links, devices or any member that is not a plain file or directory, and SHALL create no release.

#### Scenario: Symlink to a host file
- **GIVEN** an archive whose `index.html` is a symlink to a host file
- **WHEN** it is deployed
- **THEN** the job fails with "non-regular" in its message and the previous release keeps being served

#### Scenario: Symlink in a zip
- **GIVEN** a zip with a symlink member
- **WHEN** it is deployed
- **THEN** the job fails the same way

### Requirement: Paths that escape
The system SHALL fail the job when an archive member has an absolute path or a `..` component, naming the offending path.

#### Scenario: Dot-dot member
- **GIVEN** a tar with a member named `../x`
- **WHEN** it is deployed
- **THEN** the job fails with a message containing "'..'"

#### Scenario: Absolute member
- **GIVEN** a tar with a member named `/etc/x`
- **WHEN** it is deployed
- **THEN** the job fails with "absolute path in archive"

### Requirement: Extraction limits
The system SHALL fail the job when an archive has more entries (files and directories) than the file limit (50,000 unless changed) or would expand to more than the size limit (2 GiB unless changed), judged from the sizes it declares, and SHALL accept an archive exactly at a limit.

#### Scenario: Zip bomb
- **GIVEN** a small archive that declares a very large expanded size
- **WHEN** it is deployed
- **THEN** the job fails with "archive expands to <n> bytes (limit <limit>)"

#### Scenario: Too many entries
- **GIVEN** an archive with more entries than the limit
- **WHEN** it is deployed
- **THEN** the job fails with "archive has <n> entries (limit <limit>)"

#### Scenario: Zip that lies about its size
- **GIVEN** a zip whose data is larger than the size it declares
- **WHEN** it is deployed
- **THEN** extraction stays within the declared size or fails

### Requirement: Content layout
The system SHALL serve the content of a lone top-level directory of the archive (such as `dist/`) as the root of the release, and SHALL set directories to mode 755 and files to 644, except that a file of a tar archive that its owner could execute gets 755.

#### Scenario: Wrapped build
- **GIVEN** a zip with everything under `dist/`
- **WHEN** it is deployed
- **THEN** `index.html` is at the root of the release

#### Scenario: Several top-level entries
- **GIVEN** a zip with several top-level entries
- **WHEN** it is deployed
- **THEN** they are kept as they are

#### Scenario: Executable in a tar
- **GIVEN** a tar whose `run.sh` is executable by its owner
- **WHEN** it is deployed
- **THEN** the file has mode 755 and the other files 644

### Requirement: Releases are per commit and the current release switches atomically
The system SHALL keep the content of a deploy as the release named after the commit in the slot of its environment, and, when the commit is not the one the slot currently serves, SHALL make that release the current release in one atomic step after extraction succeeds, so that visitors see either the old or the new release and the web server needs no reload.

#### Scenario: Switch
- **GIVEN** `prod` serves commit A
- **WHEN** commit B is deployed
- **THEN** `prod` serves B and A stays as an older release

#### Scenario: Failure keeps the old release
- **GIVEN** `prod` serves commit A
- **WHEN** a deploy of B fails during extraction
- **THEN** `prod` still serves A

#### Scenario: Redeploy of an older commit
- **GIVEN** the slot of `next` holds releases of commits A and B and serves B
- **WHEN** A is deployed again
- **THEN** the release of A holds the new content and `next` serves A

### Requirement: Deploy provenance
The system SHALL record in the slot the site, environment, branch, commit, run URL and time of its last successful deploy.

#### Scenario: Next deployed
- **GIVEN** a deploy of `main` to `next`
- **WHEN** it succeeds
- **THEN** the slot's record names `main`, the commit and the deploy time

### Requirement: One job at a time per site
The system SHALL process the jobs of a site, and the pruning of its slots, one after another, never at the same time.

#### Scenario: Two deploys queued
- **GIVEN** two deploys to the same site are accepted together
- **WHEN** the host processes them
- **THEN** the second starts after the first has finished

### Requirement: Teardown of a branch
The system SHALL remove, on a teardown job, every preview of the given branch of the site, leave `prod`, `next` and the previews of other branches alone, and report `success`, also when it found no preview of the branch.

#### Scenario: Two previews of a branch
- **GIVEN** two previews of `feat/x` and one of `feat/y`
- **WHEN** `feat/x` is torn down
- **THEN** both previews of `feat/x` are removed, their URLs no longer serve content, and `feat/y` remains

#### Scenario: Nothing to remove
- **GIVEN** no preview of the branch
- **WHEN** it is torn down
- **THEN** the job ends as `success`

### Requirement: Failures hide host internals
The system SHALL put the reason in a job's public status only for failures it expects (download, digest, archive), and SHALL for any other failure show "internal error (see host log <id>)" and keep the detail in the host's log of the job.

#### Scenario: Unexpected error
- **GIVEN** an unexpected failure while processing a job
- **WHEN** the status is read
- **THEN** its message is "failed: internal error (see host log <id>)" and contains no host paths

### Requirement: Terminated jobs fail visibly
The system SHALL record a job interrupted by SIGTERM or SIGINT (for example a service stop) as a `failure` whose message says it was killed by a signal.

#### Scenario: Stop during a deploy
- **GIVEN** a deploy in progress
- **WHEN** the receiving service is stopped
- **THEN** the job's status becomes `failure`

### Requirement: Listing follows the job
The system SHALL show a deploy in the listing as deploying from the moment its worker starts, also while waiting for another job of the site, and SHALL refresh the listing with the result before the final status becomes visible.

#### Scenario: Client sees success
- **GIVEN** a client reads status `success`
- **WHEN** it then reads the listing
- **THEN** the deployed environment is already there

#### Scenario: Failure shown
- **GIVEN** a deploy fails
- **WHEN** the status shows `failure`
- **THEN** the listing already shows it as failed
