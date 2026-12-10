# Product

> Temporary design context for the web UI redesign (#55). Everything under
> `design/` is deleted once the web UI is implemented (#56 and follow-ups).

## Platform

web

## Stack

Prototypes: plain static HTML and CSS, no JavaScript framework, no build step.
The production stack is undecided and belongs to #56 (Python stdlib server vs a
small framework, server-rendered HTML + htmx vs SPA). Prototypes must stay
portable to server-rendered HTML.

## Users

A single technical operator who runs a NixOS host with muelle. Comfortable
with commit hashes, logs, paths, systemd units and wp-cli output; configures
everything declaratively in Nix. No non-technical audience. Authorization v1
is one admin group with full access; identity comes from the reverse proxy
(trusted forward-auth headers), so the UI always knows who the user is.

The operator opens the UI in four situations, all of them frequent:

- **Routine glance:** is everything healthy? Backups fresh, updates pending,
  checks green, disk usage, previews about to expire.
- **Following a deploy:** arriving from a CI run or a pull request link to see
  the job progress, its log and the preview URL.
- **Reacting to an alert:** arriving from an email or Telegram alert, possibly
  on a phone, to understand what failed and how bad it is.
- **Deliberate action:** restore, backup preview, accept a visual baseline,
  rollback or promote. Careful, desktop work.

## Product Purpose

muelle is growing from a pull-based CI/CD receiver for static sites into a
self-hosted web platform manager for NixOS hosts: one place to deploy,
inspect, back up, preview, restore, update and check every site on a host,
whatever its kind (static, WordPress, later Node/JVM apps). The web UI is
where the operator sees all of that state and triggers the few actions that
are not declarative. Success: the operator knows the state of every site in
seconds and can perform a destructive action without fear of hitting the
wrong environment.

## Positioning

The NixOS module is the only authority on which sites, environments and paths
exist; CI never gets shell access. The UI therefore is not a control panel
that creates or configures sites: configuration lives in Nix, and the UI
shows state and queues a small set of operational actions as jobs for the
host's worker. It is read-mostly by design.

## Operating Context

- Sites have a `kind` (static, WordPress; more later) and a registry entry
  with domain, prod URL, capabilities and CI settings.
- Static sites: slots `prod`, `next` and one preview per commit
  (`<hash>-<site>.<domain>`), releases per slot (sha, deploy time, current),
  preview TTLs, jobs with status and logs. Admin CLI today: `status`,
  `releases`, `prune`, `teardown`, `rm`, `jobs`, `log`.
- WordPress sites (experimental): inventory through a per-site helper (core
  version, plugins and themes with pending updates, database size, disk,
  checksums), FastCGI page cache metrics.
- Planned features that need views (all proposals, not built yet): per-site
  backups and inventory (#57), backup previews as ephemeral environments with
  a TTL (#59), definitive restore (#60), checks framework with smoke, e2e and
  visual diff and baseline acceptance (#61), quality analysis with Lighthouse,
  links and page weight (#62), more wp-cli integrations (#63), automatic
  updates with staging and rollback (#64), alerts (#65), change history per
  backup (#67), remote executors (#58), rollback and promote (#13).
- Every write action is queued as a job, has an audit log entry with the user,
  and destructive ones require double confirmation.
- Command-line first: every feature exists in the CLI and as JSON before it
  gets a view; the UI consumes the same data.

## Capabilities and Constraints

- Generic and public: no operator specifics (host names, domains, networks,
  site lists) in designs. Example data uses `*.test` names.
- Served only through the host's reverse proxy behind an auth gate.
- Data sections can fail independently (e.g. one inventory section errors
  while others load) and must show their own error.
- Much of the data is a cached snapshot with a `generated_at`; freshness and
  age are first-class information.
- Undecided: whether the UI is desktop-first or mobile-friendly from the start
  (to be settled during visual work); per-site or per-role permissions (later).

## Evidence on Hand

No existing visual identity: the current static listing is explicitly
discarded and must not be used as a reference. No logo or brand assets.
Example content must be realistic but invented (`*.test` sites).

## Product Principles

1. **State before controls.** The first job is to answer "is everything
   fine, and if not, what and where?" Actions come second.
2. **Environment is never ambiguous.** Prod vs next vs preview vs staging is
   visible wherever an action or a URL appears.
3. **Destructive actions are slow on purpose.** Double confirmation, a clear
   statement of what will happen, and an audit trail.
4. **Freshness is data.** Every snapshot shows how old it is and can be
   refreshed.
5. **Kinds share a frame.** Static, WordPress and future kinds use one site
   page structure; kind-specific sections plug into it.
