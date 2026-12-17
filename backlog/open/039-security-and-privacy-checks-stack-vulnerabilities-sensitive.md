+++
title = "Security and privacy checks: stack vulnerabilities, sensitive-data leaks, exposure"
type = "idea"
origin = "manual"
created = 2026-12-11
labels = [
    "roadmap",
]
github = 86
+++

## Context and goal

**Security and privacy checks** per site, run on a schedule and on demand, stored with history and alerting through the same machinery as the rest of the checks ([[025]]). Three families:

1. **Vulnerabilities in the site's stack**: known CVEs and misconfigurations in what the site actually runs (PHP, MariaDB/MySQL, nginx, WordPress core/plugins/themes, and whatever other stacks get added later).
2. **Leaks of sensitive information**: secrets, personal data and metadata exposed by the site.
3. **Exposure and hygiene**: what an outside client can reach or learn that it should not.

Blocked by [[025]]. Related: [[026]] (quality analysis, same runner), [[028]] (updates; a security finding can trigger one), [[029]] (alerts), [[030]] (stack components: checks should follow components, not kinds), [[033]] (security headers).

## Initial proposal (to review)

**Black-box, against a URL** (prod, preview, staging; no host access needed, so it works from an executor):
- Template-based scanning with [nuclei](https://github.com/projectdiscovery/nuclei): known CVEs, exposed panels, default credentials, misconfigurations. Template selection by tags derived from the site's stack (`wordpress`, `php`, `nginx`, ...), so a new stack adds tags rather than code.
- WordPress-specific: plugin/theme/core versions vs. a vulnerability database (WPScan API or Patchstack-style feed, or nuclei's WordPress templates), xmlrpc/REST user enumeration, exposed `wp-config` backups, `debug.log`, `.git`, `.env`, `readme.html`, directory listing, open `wp-admin` without the gate.
- Transport and headers: TLS (testssl.sh or equivalent), security headers (complements [[033]]), cookie flags, CORS, mixed content, redirects HTTP→HTTPS.
- Reachability that should not exist: database, php-fpm or admin ports from outside (nmap/naabu against the public address).

**White-box, from the host's data** (muelle already has the inventory, [[017]]):
- Installed versions vs. advisories: PHP, MariaDB, WordPress core/plugins/themes; for the Nix closure, `vulnix` or an equivalent over the system closure.
- Config audit: `wp-config` salts and file permissions, users with weak roles or stale admins, unused plugins, database users and grants.

**Leaks of sensitive data:**
- Secrets in the web root and in releases/uploads: gitleaks or trufflehog over the site's files, plus the deployed static artifact before it goes live (could gate a deploy).
- Image metadata: EXIF/GPS and author/device fields in uploads and static assets (exiftool); report, and optionally offer stripping.
- Other: exposed backups/dumps (`*.sql`, `*.zip`, `*.bak`), source maps, `.git` directories, emails/phones in public pages, PII in logs, API keys in JS bundles.

**Reporting:**
- Findings as JSON per run with severity, stable fingerprint, evidence and remediation hint; diffed against the previous run so only **new** findings alert; per-site suppressions (accepted risk, with reason and expiry) in the operator's Nix config.
- Severity thresholds per run context, as in [[025]]: `update` (a new high/critical finding blocks or rolls back), `scheduled` (alert), `manual` (informational).

**Safety:**
- Active scanning only against sites the operator declares, never third-party targets; rate limits and a scan allowlist per site; no destructive templates (nuclei's `intrusive`/`dos` tags excluded by default).
- Scanner output may contain secrets: stored with restricted permissions and redacted in the UI/alerts.

## Open decisions

- Tool set and packaging in Nix (nuclei and its template updates, gitleaks, exiftool, vulnix, testssl.sh); how template/feed updates are pinned vs. fetched.
- Vulnerability data source for WordPress plugins (free feeds vs. API keys; keys must come from the operator's secrets, never from muelle).
- Which checks run black-box from an executor vs. white-box on the host; relation to [[022]].
- Finding schema, fingerprinting and suppression format; retention.
- Whether secret/EXIF scanning of a static artifact runs in the CI action (before deploy) or only on the host after deploy.
- Default cadence and scan intensity; thresholds that alert ([[029]]).

## When starting this issue

- [ ] Refresh this issue's context with what the blocking issues actually resolved and implemented.
- [ ] Review ADR 0001 (decoupling): does this phase couple something new (scanner choice, vulnerability feed), or is it time to decouple something?
- [ ] Review `docs/src/explanation/host-contract.md` and update it with any new host assumption.
- [ ] Resolve the open decisions above (or record why they are deferred) before implementing.
