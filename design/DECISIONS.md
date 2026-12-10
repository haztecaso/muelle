# Decisions

Each decision: what, because, from which reference. Written as the rounds close.

## Round 1: register, type, palette (jobs list)

- **A1 register: c, frame.** Square box with a 1px dark border and a grey strip as header; content below. The
  densest-with-structure option; it comes from sourcehut's header strips and form boxes. No fill panels, no rows
  without borders. The panel (a) and plain rows (b) are discarded.
- **A2 type: sans UI, mono for data.** Interface text in the system sans face; ids, times, counts, hashes, paths
  and logs in monospace. All-mono is discarded for the UI as a whole, but mono stays the voice of data.
- **A3 palette: grey light theme and dark theme, with a switch.** Light is a grey ground with lighter boxes. The
  theme follows `prefers-color-scheme` by default and a toggle in the top bar overrides it (remembered in the
  browser). White is discarded.
- Fixed from the references (no choice needed): HN-style plain text top bar, sourcehut breadcrumb strip,
  square buttons, status as icon + word, relative times with the exact time in `title`.

Record of the round: `rounds/01-register-type-palette/` (frozen, uses its own copy of the old kit).

## Round 2: dashboard

- **A4 structure: a box per site, plus a summary bar and an alerts section taken from option c.** Order: title row,
  summary bar, alerts, sites, recent activity (jobs and backups panels).
- **Summary bar:** one square strip, each cell a link to its page. Sites (with breakdown), alerts, backups (age of
  the oldest and of the newest, not a ratio), updates (number of *sites* that need them), jobs, disk last.
- **Alerts (was "needs attention"):** the name is now "alerts", pending the alerts feature (#65). The section
  exists only when there are alerts; otherwise a single calm line. Alerts also show inside each site box on a
  dedicated line, with an edge mark on the box.
- **Inventory age:** under 15 minutes only the age is shown; older, a message and the refresh button.
- **Site boxes** carry a small screenshot of the site (placeholder drawings in the prototype).
  - *Static:* "deploys", not slots; prod, next and previews at one level with three label styles (filled, solid
    outline, dashed outline); previews show their branch; finished deploys link to the preview or site URL and to
    the commit; no countdown for expiry.
  - *WordPress:* updates in three groups (core, themes, plugins), emphasised with weight and underline, no colour,
    no "!" and no parentheses; extra rows: version with PHP, plugins, theme, backup, size (files and database), cache hit.
- Info-level alert about the expiring preview dropped (no countdown). "6 updates pending" is no longer an alert:
  the updates cell and the highlighted line carry it.
- (2b) Thumbnail on the right of the box. Static deploys as a description list, no boxed labels: `prod` bold, `next`
  regular, previews labelled with their branch name in muted monospace. "Recent activity" (jobs, backups) comes
  before the site boxes.
- (2c) Backups panel dropped (the summary bar's backups cell is enough). Jobs and alerts side by side in one row,
  jobs on the left. Alert rows are stacked (status and site, message, time and action) so they fit half the
  width. With no alerts the right column holds the calm line. The "Recent activity" heading is gone; "Sites" stays.

Round 2 closed. Its components moved to `kit/components.css` (boxes, summary bar, alert rows, deploys list,
thumbnails, jobs panel); the round keeps its own copy for the record.

## Round 3: status and environment

- **A6 status: icon + word**, as in the dashboard. No edge bars on rows (only the existing mark on site boxes that
  carry alerts).
- **A7 environment: plain label.** `prod` bold, `next` regular, previews by branch name. No rules, no banner, also
  on confirmation pages and job headers; the environment is a line in the `dl` and in the title.

Record of the round: `rounds/03-status-environment/`.

## Round 4: site page

- **A8 navigation inside a site: tab strip** (sr.ht style: square tabs, the active one joined to the content). On
  mobile it becomes a stacked, full-width list with the active item shaded, as sr.ht does.
- **A9 overview layout: facts sidebar, always on the right.** Facts (thumbnail, domain and links, version, updates,
  plugins, theme, backup, size, cache hit) in a 320 px column. Alerts, the main box (deploys for static,
  updates for WordPress) and the site's jobs stack in the left column; alerts do not span the sidebar. On mobile
  the order is alerts, facts, main box, jobs.
- Static sites have the tabs Overview, Releases, Jobs, Config; WordPress sites Overview, Backups, Updates, Jobs,
  Config. Only Overview is designed so far.
- Components moved to `kit/components.css`. Record: `rounds/04-site-page/`.

## Round 5: job page and log

- **A10 log: b, log table** (Axiom style). Columns: line number (a permalink, the targeted line is highlighted),
  time, level, step, message. Message keys in bold (`expected=… got=…`), monospace throughout, a 3 px edge bar on
  warnings and errors (warning colour, error colour), error messages in the error colour. No per-step headers.
- **Job page:** details box (action, site, environment, ref with commit link, trigger, started, duration, result)
  and steps box side by side; the steps box carries the action button (Re-run for a failed job, Cancel for a
  running one). Log box below, with a level filter, a text filter, "raw" and "download". A running job shows a
  "following the job" line at the bottom.
- Components moved to `kit/components.css`. Record: `rounds/05-job-log/`.

## Round 6: restore flow and metrics

- **A11 destructive flow: a, one confirmation page.** Title in the site's tabs (Backups), then boxes: what is
  restored (site, archive, time, size) with a warning of what will be replaced and the safety backup; what will
  happen (numbered steps, and the fallback); confirm (type the site name, a button that restates the target,
  cancel). No modal, no second page, no checkbox, no pre-flight checks box for now (a check that fails would be
  shown above the confirmation when the real checks exist). Partial restores (database only, files only) are not
  offered in the first version; they are an open decision of #60.
- **A12 metrics: a, widgets.** Page cache box with a stats row (requests, hit ratio, bypass, purges), a 24-bar
  hourly hit-ratio chart in one neutral colour and range links in the header; below, two-column widgets with label
  + number + share rows over a grey bar (responses by status, why requests bypass), the cache store and disk as
  plain key/value lists. Squares, no tints, one ink colour. "Metrics" is a new tab on WordPress sites.
- Components moved to `kit/components.css`. Records: `rounds/06-restore-metrics/`.

## Round 7: mobile

- **A13 top bar: a, wraps over lines.** The text links wrap as plain text, no menu toggle, no hidden links.
- **A13 section tabs: a, stacked list.** Full-width list, active section shaded, as sr.ht does on mobile.
- **Theme toggle moved to the footer** (all widths). The top bar keeps only the operator's name at the right; on
  mobile that name drops to its own line. The footer holds: theme (auto, light, dark), docs link, version and host.
- Fixed without a choice: boxes in one column, tables as stacked rows, summary bar two cells per row, facts with the
  thumbnail above the list, dark theme unchanged.
- Record: `rounds/07-mobile/` (frames of the real pages). `kit/params.js` is prototype-only.

Contrast check (WCAG AA, 4.5:1 for text) in both themes over the three surfaces (ground, box, header strip): the light
theme's muted text, status colours and strip were adjusted so every pair passes (`--muted #4d555e`, `--strip
#d6d9dd`, `--ok #16672a`, `--bad #a81a2a`, `--warn #7a4d00`). The dark theme passed as it was.

## Round 8: the rest of the screens, states, consistency

- Built from the kit only, to confirm it holds: sites, jobs, backups, a site's backups, checks, alerts, audit log,
  previews (`rounds/08-screens/`). Nothing in the kit had to change for them except a notice component, empty
  state and filter row; checks and alerts are marked in-page as proposals (#61, #65).
- **States** (`rounds/08-screens/states.html`): empty (no jobs, no results, a tab with nothing, no alerts, first run),
  errors (part of a page failed, service down, no identity, not found, a wrong form field) and waiting (refresh in
  progress, old data, a slow read, a running deploy). One notice component with an edge mark; no spinners,
  skeletons, toasts or modals.
- **Alerts changed during the rounds:** "updates pending" is not an alert and a preview expiring is not either, so
  `data.md` lists three open alerts, not four (the sample data there still shows the older list).
- **Footer** carries the theme toggle, docs, version and host.
- The design system summary is `README.md`; it is the input for #56.

## Round 9: the rest of the site tabs

- **Static site:** Overview, Releases, Jobs, Config. Releases = slots table (prod bold, next plain, previews by
  branch in muted mono; promote link on next) + kept releases of prod with roll back links. Promote and roll back use
  the same confirmation page as restore (type the site name, button restates the target, list of steps). Both are
  proposals (#13).
- **WordPress site:** Overview, Backups, Updates, Jobs, Metrics, Config. Updates = core box, summary box, plugin and
  theme tables with "update to" in bold underline. Applying updates from muelle is a proposal (#64); the page
  says so and points to wp-admin / wp-cli.
- **Config tab (both kinds):** read-only. The options come from the NixOS configuration, grouped (Address, Deploys,
  Serving, Runtime), with the option name in muted mono. Secrets: only "configured", never path or value. No
  editing in the UI: the source of truth stays in Nix.
- **Jobs tab:** the global jobs table filtered to the site.
- Mobile: stacked table cells keep times, sizes and ids unbroken (`nowrap`).

## Round 10: checks tab, metrics with Umami, raw config, captures in backups

- **Config tab shows the raw Nix** of the site, highlighted on the server (tokens: keyword, string, comment, attribute,
  number; colours checked for contrast in both themes), with the file name, the line range and a link to the file on
  GitHub. Below it, folded, the evaluated options with defaults. Still read-only.
  *Open for implementation:* the module system exposes the defining file but not its text or lines. muelle would have
  to read the file from the flake source at build time (so it can only show files in the store) and the GitHub URL needs
  an option (a base URL for the configuration repository; the relative path comes from the flake source). Showing code
  means a secret written inline would be shown too, so it should be opt-in per host and the page warns that
  secrets belong in `secretFile`. Needs an entry in `host-contract.md` when implemented.
- **Metrics tab, for both kinds.** Static sites get it too: traffic and errors from the access log do not depend on
  the kind. Rule: **one box, one data source, a box appears only if its source is enabled for the site**; each box
  header names its source. Umami is optional, read-only (API token file on the host, website id per site), cached
  a few minutes, nothing stored by muelle, with an "open in Umami" link and time ranges. It shows visitors, pageviews,
  bounce rate and visit time with the change against the previous period, a daily chart, top pages, referrers,
  countries and devices. Without Umami the box says so and links to how to enable it.
  Other candidate boxes, each with its source: page cache (#73), responses by status class and latency from the access
  log (#73 open decision), Lighthouse, page weight and broken links (#62), TLS certificate days left (ACME),
  PHP version and php-fpm pool use (#63), errors from the nginx and PHP logs, disk over time (inventory, borg), backup
  size and duration trend (borg), check response times (#61), WordPress cron health.
- **Checks tab, for both kinds** (#61): summary bar (last run, result, baselines, next run), a table of the declared
  checks with rule and last result, and the runs with their context (update, change, scheduled, manual; for static
  sites also deploy). The context is the policy, and is explained in its tooltip and on the run page. "Run now" is a
  form with a target (prod, next, a preview). Definitions stay in Nix: the tab links to them in Config.
  A run page lists the results and shows the failed visual checks as baseline, current and difference.
  The visual diff page has three images side by side (no overlay or slider: they need JavaScript) and one button,
  "Accept as new baseline". It is one click, not a confirmation page, because it is reversible (the previous baseline
  is kept 30 days) and recorded in the audit log. If the site has an open critical alert, the page says so before
  you accept.
- **Backups with captures** (#67, #59): the list gets a thumbnail of the home page, the percentage changed against the
  previous backup, and what changed (inventory). The percentage here is informational: no pass or fail, no colour,
  bold when 5% or more, because backups have no threshold. A backup has its own page: facts, captures of several
  pages and viewports side by side with the previous backup, and the changes since the previous backup (plugins,
  size, database, page weight, Lighthouse, checks), with previous and next links, restore, and "open as preview".
  Backups taken before captures exist show "no capture". Captures are taken against prod right after each backup.
- Proposals marked in the pages: checks (#61), captures and comparison (#67), open as preview (#59), the `umami` and
  `checks` Nix options.

## Round 11: one unified mockup, simplified

`unified/index.html` (built by `unified/build.py` from the round pages) joins everything decided in rounds 1-10 in a
single page with hash routes, one site per kind (`atelier-ruiz.test` WordPress, `notebook.test` static) so the data
is consistent across tabs. Simplifications, all proposals until the maintainer agrees:

- **Top bar: dashboard, jobs, backups, alerts, audit log.** The "sites" page is gone (the dashboard already is the
  site list) and so is the global "checks" page (checks live in the site's tab).
- **Site tabs, one set per kind:** WordPress Overview, Backups, Checks, Metrics, Config; static Overview, Releases,
  Checks, Metrics, Config. The Updates tab is folded into the overview's updates box and the Jobs tab into the
  overview's jobs box plus the global jobs list (`all jobs of this site »`).
- **Check run and visual diff are one page:** run facts, results, the failed comparison (baseline, this run,
  difference) and "Accept as new baseline". The separate diff pages (checks and backups) are gone; the backup page
  already shows the captures side by side.
- **Restore has no acknowledgement checkbox**: typing the site name and the button that restates the target are the
  confirmation (as round 6 decided). Promote and roll back keep the same page shape.
- **Prototype variants removed:** one log style (table), no demo switches. One status per site box.
