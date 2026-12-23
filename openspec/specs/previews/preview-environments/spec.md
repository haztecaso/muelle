# preview-environments Specification

## Purpose

How a preview made by CI is kept apart from prod, who can open it, how many exist and for how long. The deploy protocol, releases, slots, URLs and the listing are specified with the deploy and environments specs, the vhosts with the static sites, and removal by teardown or by hand with the worker and the admin CLI.

## Requirements

### Requirement: Preview hosts never serve prod
The system SHALL serve on the hosts of a site under the host domain only that site's `next` and preview slots, never its `prod`.

#### Scenario: Prod under the host domain
- **GIVEN** site `site-a` has a prod release
- **WHEN** a visitor opens `prod-site-a.<host domain>`
- **THEN** the answer is not the prod content

#### Scenario: A hash of another site
- **GIVEN** a preview of `site-a` and another site `site-b`
- **WHEN** a visitor asks for the first one's hash under the name of `site-b`
- **THEN** the answer is 404

### Requirement: Previews are gated by the operator's gate
The system SHALL merge the operator's gate, and then the site's own preview additions, into every next and preview host under the host domain, and SHALL NOT itself authenticate visitors: without a gate they are open.

#### Scenario: A gate in place
- **GIVEN** the operator configured a gate that answers 401 to visitors without credentials
- **WHEN** such a visitor opens a preview under the host domain
- **THEN** the answer is 401

#### Scenario: A site adds to the gate
- **GIVEN** a site declares additional configuration for its preview hosts
- **WHEN** a preview of that site is requested
- **THEN** that configuration applies to it after the gate's

#### Scenario: Prod stays open
- **GIVEN** a gate on the preview hosts
- **WHEN** a visitor opens the prod host of the site
- **THEN** the gate does not apply

### Requirement: Public previews drop the gate on the apex
The system SHALL, for a site with public previews switched on, serve its next and previews directly at `next.<apex>` and `<hash>.<apex>` without the operator's gate, SHALL report those URLs to CI and in the listing, and SHALL keep the URL under the host domain gated.

#### Scenario: Public preview
- **GIVEN** site `site-a` with preview apex `site-a.test` and public previews on
- **WHEN** CI deploys a preview and a visitor with no credentials opens `https://<hash>.site-a.test/`
- **THEN** they get the preview and the job's URL is that address

#### Scenario: The gated URL stays gated
- **GIVEN** the same site
- **WHEN** a visitor with no credentials opens `<hash>-site-a.<host domain>`
- **THEN** they are refused by the gate

#### Scenario: Prod is not served by the apex hosts
- **GIVEN** the same site
- **WHEN** a visitor opens `prod.site-a.test`
- **THEN** the site's preview hosts do not answer it with prod content

### Requirement: Public previews have their own settings
The system SHALL let the operator give the public preview hosts of a site their own configuration, separate from the gated preview hosts, and SHALL apply neither the gate nor the site's gated-preview additions to them.

#### Scenario: Error page on the public host
- **GIVEN** a site sets an error page for its public previews only
- **WHEN** a visitor requests a missing path on the public preview host
- **THEN** the error page is served, and the gated host is unaffected

### Requirement: Previews are not indexed
The system SHALL send `X-Robots-Tag: noindex, nofollow` on the responses that serve a next or preview slot, gated or public (the redirect from the apex to the gated host carries no such header).

#### Scenario: Headers of a public preview
- **GIVEN** a public preview
- **WHEN** a visitor requests it
- **THEN** the response has the noindex header

#### Scenario: Gated preview
- **GIVEN** a gated preview
- **WHEN** an authorised visitor requests it
- **THEN** the response has the noindex header

### Requirement: Previews are not isolated from each other
The system SHALL give each preview its own host name but SHALL NOT otherwise isolate previews: those under the host domain are subdomains of one domain, shared with the listing and the status path, so content in one is same-site with the others. This is a known limitation.

#### Scenario: Two previews of different branches
- **GIVEN** two previews of different branches of one site
- **WHEN** their URLs are compared
- **THEN** both are hosts under the same host domain

### Requirement: Previews expire after their last deploy
The system SHALL remove a preview whose last deploy is older than the site's preview lifetime in days (30 unless the operator changed it for all sites or for one, no expiry when it is null), when pruning runs, which it does daily with a delay of up to an hour and whenever the operator prunes.

#### Scenario: Old preview
- **GIVEN** a preview last deployed 31 days ago and the default lifetime
- **WHEN** the daily prune runs
- **THEN** the preview is removed, is no longer served and no longer appears in the listing

#### Scenario: At the boundary
- **GIVEN** a preview deployed exactly at the lifetime
- **WHEN** pruning runs
- **THEN** it is kept

#### Scenario: Expiry off
- **GIVEN** a site whose preview lifetime is null
- **WHEN** the prune runs
- **THEN** its previews are kept however old they are, and only the count limit or a teardown removes them

#### Scenario: Slot without record
- **GIVEN** a preview slot whose deploy record is missing or unreadable
- **WHEN** pruning runs
- **THEN** its age is taken from the slot's own modification time

### Requirement: Previews are limited in number per site
The system SHALL keep at most a configured number of previews per site (10 unless the operator changes it for all sites), removing those whose last deploy is oldest first after each preview deploy and whenever pruning runs, and SHALL NOT count the `next` environment.

#### Scenario: One too many
- **GIVEN** a site with the limit reached
- **WHEN** CI deploys a preview of another commit
- **THEN** the preview with the oldest last deploy is removed and the new one is served

#### Scenario: Lowered limit
- **GIVEN** a site with six previews
- **WHEN** the limit becomes 4 and pruning runs
- **THEN** the two with the oldest deploys are removed
