# muelle web UI: design system

Input for #56. Temporary: this folder is deleted by the PR that implements the UI. What is worth keeping moves into
the UI's own docs; the decisions with their reasons are in [`DECISIONS.md`](DECISIONS.md), the references they
come from in [`REFERENCES.md`](REFERENCES.md), the user and purpose in [`PRODUCT.md`](PRODUCT.md).

## Look in one paragraph

A technical operator's tool in the manner of sourcehut: square, hand-written, no ornament. Plain-text top bar
(Hacker News), a grey breadcrumb strip, boxes with a 1 px dark border and a grey header strip, square buttons, no
cards, shadows, pills, icons beyond four status glyphs, or colour for decoration. System sans for the interface,
system monospace for data (ids, times, counts) and for hashes, paths and logs. Light grey theme and dark theme
(system preference, with a toggle in the footer).

## Rules that hold everywhere

- Colour means state, nothing else. Status is an icon **and** a word (`✓ ok`, `! warning`, `✗ critical`,
  `● running`, `○` not started), never colour alone.
- Times are relative in the page (`3 days ago`) with the exact UTC time in `title`; durations and counts in
  monospace. No countdowns.
- Links look like links (blue, underlined). Primary actions are square buttons; a destructive one restates its
  target (`Restore kettle-reviews.test`).
- No modals, toasts, spinners, skeletons or tooltips-as-content. A long operation is a job with a page; an
  error or empty state is a box on the page.
- The environment is plain text: `prod` bold, `next` regular, previews by branch name in muted monospace.
- The host name is always in the breadcrumb strip. The operator's name is at the right of the top bar.
- Server-rendered HTML that works without JavaScript. The only script is the theme toggle (`kit/theme.js`, 0.9 KB);
  everything else (filters, pagination, search, confirmation) is links and forms.

## Tokens (`kit/kit.css`)

Role-named custom properties; the components never use a literal colour.

| Token | Light | Dark | Used for |
|-------|-------|------|----------|
| `--bg` | `#e9eaec` | `#1b1e21` | page ground |
| `--panel` | `#fafafa` | `#131618` | box body, inputs' surroundings |
| `--strip` | `#d6d9dd` | `#2b3035` | breadcrumb strip, box headers |
| `--ink` | `#1d2024` | `#e6e8ea` | text |
| `--muted` | `#4d555e` | `#9aa3ab` | secondary text, labels |
| `--link` | `#0236d0` | `#5aa2ff` | links, running |
| `--rule` | `#b9bec4` | `#3b4248` | hairlines inside boxes |
| `--frame` | `#1d2024` | `#6f7880` | box borders |
| `--ok` `--warn` `--bad` | `#16672a` `#7a4d00` `#a81a2a` | `#3fbf5a` `#e0a83a` `#ff6b6b` | status, edge marks |

All text pairs on the ground, the box and the header strip pass WCAG AA (4.5:1) in both themes (checked, see
`DECISIONS.md`). `--sans` and `--mono` are system font stacks, no web fonts. Base size 15 px, line height 1.5;
`h1` 1.9 em, `h2` 1.25 em, data 0.93 em.

## Layout

- One column, `max-width: 1100px`, centred, 1 rem side padding. No full-width bleed.
- Site overview: left column (alerts, main box, jobs) and a 320 px facts column on the right. Below 760 px:
  one column, in the order alerts, facts, main box, jobs.
- Dashboard: summary bar (six linked cells), then jobs and alerts side by side, then the site boxes in two columns.
- Breakpoint: 760 px. Below it boxes stack, tables become stacked rows (a block per row, cells inline), the summary
  bar is two cells per row, the thumbnail goes above the facts list, section tabs become a full-width list, the top
  bar wraps over lines.

## Components (`kit/components.css`)

| Component | Markup | Notes |
|-----------|--------|-------|
| Top bar | `.topbar > .in` with `<b>`, `<a>`, `.sep`, `.right` | current page `aria-current="page"` (bold) |
| Breadcrumb strip | `.crumbs > .in` | host first |
| Page header | `.shead` with `h1`, `.muted` kind, `.right` status | |
| Section tabs | `nav.snav > a[aria-current]` | square tabs; WordPress: Overview, Backups, Updates, Checks, Jobs, Metrics, Config; static: Overview, Releases, Checks, Jobs, Metrics, Config |
| Box | `.box > .hd (h2, .muted, .right) + .bd` | the only container; `.mk[data-h]` adds a 4 px edge on a box carrying an alert |
| Status | `.status[data-s] > .g + word` | `ok warning critical running failed todo` |
| Key/value list | `dl.kv` | labels muted |
| Table | `table.tbl` (+ `.num`, `.nw`) | header uppercase 0.85 em; stacked rows on mobile |
| Summary bar | `nav.stats.box > a.stat` | each cell links to its page |
| Site box | `.box.site` with thumbnail (`.sb`) | thumbnail 100 px, right; alerts on a dedicated line |
| Deploys list | `ul.deps > li.dep` | prod, next, previews |
| Updates | `.upd` with `.u-on` / `.u-off` | core, themes, plugins; pending groups bold and underlined |
| Facts column | `.box.facts` | thumbnail, domain and links, version, updates, plugins, theme, backup, size, cache |
| Job page | `.jrow` (details, steps) + `.logbox` | steps box carries Re-run or Cancel |
| Log table | `.lgt table` | line number permalink, time, level, step, message with bold keys; 3 px edge bar on warn and error |
| Confirmation | `form.confirm` | type the site name; button restates the target; cancel link |
| Notice | `.notice[data-s="info warning error"]` | 4 px left edge; used for errors, old data, work in progress |
| Empty state | `.empty` | one bold line, one line of explanation, one link |
| Widgets | `.statsrow`, `.chart`, `.rows` (grey bar behind label + number), `.wgrid` | metrics; one neutral colour |
| Source code | `.srcbar` + `pre.code > .l` | line numbers by CSS counter; Nix tokens `.k .s .c .a .n`, server-side highlighting, colours in `--syn-*` |
| Screenshots | `.shot.sm/.md`, `.shots` (3 columns: baseline, current, diff) | placeholders are SVG; diff pixels pink over a faded baseline |
| Filters | `.filters` | text links separated by `|`, the current one bold |
| Footer | `.foot` | theme toggle, docs, version and host |

## Screens (prototypes in `rounds/`)

| Screen | File |
|--------|------|
| Dashboard | `02-dashboard/index.html` |
| Sites, jobs, backups, a site's backups, checks, alerts, audit log, previews | `08-screens/*.html` |
| Site overview (static, WordPress, with an alert) | `04-site-page/index.html` |
| Job page with log (failed, running, ok) | `05-job-log/index.html` |
| Restore (confirmation) and metrics | `06-restore-metrics/` |
| Empty, error and waiting states | `08-screens/states.html` |
| Checks tab, run, visual diff; metrics (Umami, cache, quality); read-only Nix config; backups with captures and comparisons | `10-checks-config/*.html` |
| Site tabs: releases, promote, roll back, jobs, updates, config (static and WordPress) | `09-site-tabs/*.html` |
| All of them at 390 px | `07-mobile/index.html` |

Checks (#61) and alerts (#65) are proposals: the pages show where their results would live, nothing more.

## What this asks of #56

- **Server-rendered HTML** with plain links and forms; the CSS is hand-written, 18 KB (4.5 KB gzipped), no
  framework, no build step needed for the styles. A component library or a utility-class framework would fight the
  look rather than help it.
- A stack that makes partial refresh optional, not required: the running-job page can follow the log with a
  meta refresh or a small fragment swap (htmx-style) and still work as a plain page.
- Relative times rendered on the server with the exact UTC time in `title`.
- Every list is a URL: filters, search (`status:failed site:notebook.test`) and pagination are query strings.
- Write actions are POST forms behind the confirmation page; each starts a job and redirects to its page.
- The identity comes from the proxy's header; its absence is the 403 page (`states.html`).

## Not decided

- Thumbnails: the prototypes draw placeholders. Real captures need a producer (checks, #61/#62) and a storage
  place; without them the site box simply has no thumbnail.
- Checks and alerts content (see above); notification settings.
- Partial restores (database only, files only): open in #60.
- Whether the facts column of a static site shows more than the prototype does.
- Promote, roll back (#13) and applying updates (#64) are shown as proposals.
- Where the raw Nix and the GitHub link come from: see DECISIONS.md, round 10.
- Umami integration options (host URL, token file, per-site website id) and its issue.
- Print styles, keyboard shortcuts, accessibility testing with real assistive technology.
