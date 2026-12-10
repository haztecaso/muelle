# sourcehut (sr.ht): research notes

## Summary

- A trimmed **Bootstrap 4** compiled from SCSS (only some partials imported), restyled flat: no border radius, no
  shadows, no gradients, no webfonts. It uses the system `sans-serif` and `monospace`, at 16px with a line height of 1.5.
- Two colours do most of the work. Links are blue (`#0242f2`) and underlined. Panels are light grey (`#f8f9fa`).
  Green, red and blue are only for status words and icons (`text-success`, `text-danger`, `text-info`).
- Navigation is a row of plain-text **tabs on a grey strip** (`#ddd`, 3px rule). Breadcrumbs look like paths
  (`~user/repo/commits/master`).
- Content is a sidebar of metadata (`dl` with bold `dt`) next to a main column of "event" boxes or a bordered table.
  Logs sit in a dark `#333` table with line-number anchors.
- Pages are server-rendered and work without JS. A running build page reloads itself with a meta refresh. Dark mode
  comes from `prefers-color-scheme` only. About 125 KB of CSS per service (about 20 KB gzipped). The HTML is small,
  1.5 KB for a 404 page.

## Pages visited and screenshots

The screenshots are in `shots/srht/`, at 1440x900 ("-desktop") and 390x844 ("-mobile"). A few extras are tall
captures or dark mode.

**How they were taken.** sr.ht answers **502 to the `HeadlessChrome` user agent** and has an Anubis "not a bot"
check on some lists pages, so I did not point headless Chromium at it. I fetched each page's HTML and its
service CSS with plain `curl`, then rendered them locally with network access disabled. The layout is faithful.
Avatars and badge images are missing. A few logged-out pages are disabled "due to load" (git tree, git log, and
so git commits), and lists threads and patchsets sit behind the bot check, so those could not be captured.

| # | Page | URL | Shots |
|---|------|-----|-------|
| 01 | Hub home (logged out) | https://sr.ht/ | `shots/srht/01-hub-desktop.png`, `-mobile` |
| 02 | Project hub page | https://sr.ht/~sircmpwn/sourcehut/ | `02-project-*` |
| 03 | User's git repositories (profile + list) | https://git.sr.ht/~sircmpwn | `03-git-repos-*` |
| 04 | Repo summary | https://git.sr.ht/~sircmpwn/core.sr.ht | `04-git-summary-*` |
| 05 | Repo refs (tags + branches) | https://git.sr.ht/~sircmpwn/core.sr.ht/refs | `05-git-refs-*` |
| 06 | "Page disabled" notice (tree, log) | https://git.sr.ht/~sircmpwn/core.sr.ht/log | `06-git-page-disabled-*` |
| 07 | builds: user's job list | https://builds.sr.ht/~emersion | `07-builds-list-*` |
| 08 | builds: successful job | https://builds.sr.ht/~sircmpwn/job/1960102 | `08-builds-job-success-*` |
| 09 | builds: failed job | https://builds.sr.ht/~emersion/job/1960055 | `09-builds-job-failed-*`, `-tall`, `-dark` |
| 10 | todo: tracker (ticket table) | https://todo.sr.ht/~sircmpwn/hare | `10-todo-tracker-*`, `-tall`, `-dark` |
| 11 | todo: ticket | https://todo.sr.ht/~sircmpwn/hare/969 | `11-todo-ticket-*` |
| 12 | lists: archive of a list | https://lists.sr.ht/~sircmpwn/sr.ht-discuss | `12-lists-list-*` |
| 14 | man.sr.ht index | https://man.sr.ht/ | `14-man-*` |
| 15 | meta: log in form | https://meta.sr.ht/login | `15-meta-login-*` |
| 16 | meta: register | https://meta.sr.ht/register | `16-meta-register-*` |
| 17 | 404 | https://git.sr.ht/~nonexistent/zzz | `17-404-*` |
| 19 | man: a docs article with TOC | https://man.sr.ht/builds.sr.ht/ | `19-man-builds-docs-*` |

Source read (downloaded release tarballs):

- `core.sr.ht` 0.84.15: `scss/` and `srht/templates/`.
- `builds.sr.ht` 0.105.11: `scss/main.scss`, `templates/job.html` and `blueprints/jobs.py`.

## Stack and code findings

### How the CSS is built

- Each service has one stylesheet, `main.min.<hash>.css`, built from that service's `scss/main.scss`. It does
  `@import "base"` from core.sr.ht and adds a few rules. builds.sr.ht's own SCSS is **3.7 KB**.
- `core.sr.ht/scss/base.scss` imports Bootstrap 4 from a git submodule (`scss/bootstrap`). It imports only these
  partials: functions, variables, mixins, root, reboot, code, type, grid, tables, forms, buttons, transitions,
  dropdown, progress, button-group, input-group, custom-forms, nav, navbar, alert, utilities and print. Then come
  sr.ht's own partials: `icons`, `nav`, `events`, `highlight`. `custom-forms` and the v4 variable names show it is
  Bootstrap 4.
- The core SCSS written by sr.ht is about 30 KB in total. `base.scss` is 5.9 KB, `nav.scss` 4.3 KB, `dark.scss`
  3.7 KB and `contrast.scss` 4.2 KB. The rest is syntax highlighting (Pygments, light and dark) and tiny
  `variables.scss` and `events.scss` files.
- `contrast.scss` is an AERT colour-contrast function, `color_adjust_contrast_AERT(fg, bg)`. Link, navbar and tab
  colours are passed through it, so they are computed to keep contrast against their background.
- Compiled sizes, minified, per service:

  | Service | Raw | Gzip |
  |---------|-----|------|
  | hub | 128.6 KB | 20.8 KB |
  | git | 129.9 KB | 21.3 KB |
  | builds | 125.5 KB | 20.6 KB |
  | todo | 126.3 KB | 20.7 KB |
  | lists | 125.3 KB | 20.6 KB |
  | meta | 126.4 KB | 20.8 KB |
  | man | 123.3 KB | 20.1 KB |

  Most of that is Bootstrap's grid and utilities, which the pages barely use.
- The whole variable file:

  ```scss
  $nav-tabs-background: #ddd;
  $link-color: color_adjust_contrast_AERT(#0044ff, white);
  $pre-background: $gray-200;
  $event-background: $gray-100;
  $font_family_monospace: monospace;
  ```

### Typography

- `body { font-family: sans-serif; font-size: 1rem }`. This overrides Bootstrap's system-font stack, so Linux
  renders Liberation Sans or DejaVu and the site looks deliberately "browser default". Line height is 1.5 (from
  Bootstrap) and `pre` is set to `monospace`.
- Bootstrap's heading sizes are kept: h1 2.5rem, h2 2rem (page titles such as `#1960055` and `~sircmpwn/hare`).
- sr.ht changes h3 to 1.3rem and h4 to 1.1rem. Both get a `1px solid $gray-200` underline. They are used as
  section headings ("Tasks", "refs", "clone").
- h5 is 1rem bold. `small` inside headings is 1rem.
- Weights are 400 and bold only. Bold is used for `dt` labels and for status words such as `.status.text-success`.
- Links are underlined and lose the underline on hover. Heading links work the other way round.

### Colours actually used

Light mode:

| Use | Value |
|-----|-------|
| Text | `#212529` |
| Links | `#0242f2` (AERT-adjusted `#0044ff`) |
| Muted text | `#6c757d` |
| Tab and strip grey | `#ddd` |
| Event and panel boxes | `#f8f9fa` |
| `pre` background | `#e9ecef` |
| Table borders | `#ced4da` |
| Input borders | `#888` |
| Success | `#28a745` |
| Danger | `#dc3545` |
| Info | `#17a2b8` |
| Primary button | `#0062cc` with a `#001933` border |
| Default button | `#dee2e6` with a `#343a40` border, black text |
| Build log background | `#333` |
| Log line numbers | `#aaa` |
| Log divider | `#888` |

Alerts use Bootstrap 4's pastel colours:

- info: `#d1ecf1` background, `#0c5460` text
- danger: `#f8d7da` background, `#721c24` text
- success: `#d4edda` background
- warning: `#fff3cd` background

Dark mode (`@media (prefers-color-scheme: dark) { @import "dark" }`):

- Body `$gray-900` (`#212529`) with `#f8f9fa` text.
- Event boxes `#131618`.
- Links `#3395ff`.
- Success `#2bb34b`, danger `#ff3e3e`.
- There is no theme toggle.

### Spacing and shape

- Spacing is small and rem-based: 0.25, 0.5 and 1rem.
  - Events: `padding: .5rem; margin: .5rem 0`.
  - Table cells: `padding: .1rem .75rem`.
  - Buttons: `padding: .1rem .75rem; font-size: .9rem`.
  - Tabs: `padding: 0 1rem`.
- `border-radius: 0` everywhere: buttons, inputs and alerts. Avatars are the only rounded element (5px).
- Borders are 1px; tab strips use a 3px rule. There are no shadows. Focus uses Bootstrap's default glow, visible
  on the login input.
- Width uses Bootstrap's `.container` (max 1140px). Job, tracker and list pages use `.container-fluid` (full
  width). Below `md` the container goes to 100%.

### Icons

- Font Awesome glyphs are inlined as `<svg>` inside `<span class="icon icon-check text-success">`, with
  `path { fill: currentColor }` and `width: 1.1em`. There is no icon font and no sprite request.
- Icons in use: check, times, circle, clock, circle-notch (spinning while running), minus, caret-right, caret-left,
  envelope, rss and external-link.
- The caret-right after a button label is the one decorative flourish: "Log in ▸", "browse ▸".

### JavaScript

- Almost none. Of 17 pages, 3 had any inline `<script>` and none loaded an external script.
- The builds job page has the only notable script. It turns `<meta http-equiv="refresh">` (5s while running, 10s
  while pending or queued) into a JS reload. It also scrolls to `#bottom` when the URL asks for it.
- Log sections are native `<details open><summary>`.
- The ticket page has a small script for the comment form.

### HTML size

| Page | Size |
|------|------|
| 404 | 1.5 KB |
| Login | 2.9 KB |
| Repo summary | 10.7 KB |
| Tracker with about 25 tickets | 68 KB |
| Failed job, with the full log inlined | 87 KB |
| Successful job | 123 KB |

Logs are rendered **server-side into the HTML**, not fetched. The last 128 KiB of a log is shown, with a
"download the full log" link when it is cut.

### Forms

- Forms are Bootstrap `form-group`s with the `label` above the input.
- Text inputs and selects get `border-radius: 0; border-color: #888; padding: .25rem .375rem`.
- The login page is a narrow centred column. A "Forgot your password?" link sits on the left and the primary
  button on the right, both on one row.
- Full-width (`btn-block`) primary buttons are used for the main call to action in a sidebar or card.

### Responsive behaviour

- The Bootstrap grid stacks below `lg`: `col-lg-3` sidebar and `col-lg-9` main on the job page.
- Tab strips wrap into full-width rows on small screens (`header-tabbed` at `media-breakpoint-down(sm)`). This is
  the tracker's mobile shot, where the tabs become stacked grey rows.
- The builds list moves its status and time under each item on mobile (`d-md-none` / `d-none d-md-inline`).
- The log table scrolls horizontally on narrow screens.

## Layouts and components inventory

### Global navbar

- Logo and product name on the left, account links on the right ("Log in — Register").
- Logged in, the navbar holds service names (meta, git, builds, …) in grey text, with the current one in black.
- There is no hamburger menu.

### Page header ("header-tabbed")

- The h2 title sits inline with the tabs (`summary tree log refs`).
- The active tab is black on `#ddd`. Inactive tabs are grey text with no background.
- The header ends in a 3px `#ddd` rule.
- When there are two levels (project to repo), the second level is a full-width grey strip (`resource-nav`) whose
  active tab is white. See `04-git-summary`.
- Right-aligned actions sit in the same strip: "RSS", "Subscribe ▸".

### Header extension

- A full-width grey bar under the title holds the breadcrumb path or the description.
- Examples are the job page (`~emersion/tlstunnel/commits/<branch>`) and the project page.

### Two-column detail layout

- A narrow sidebar holds the big status line ("✗ failed" in h2), the commit message, and a `dl` of metadata
  (Owner, Created, Updated, Build manifest).
- Below the `dl` comes a small borderless table of tasks: icon, name, "view log »". Then the "go to bottom »" and
  "go to top »" links, which are `position: sticky`.
- The main column holds the logs.
- The ticket page is the same idea with the columns swapped: a description on the left, and a `dl` table (Status,
  Submitter, Assignee, Submitted, Updated, Labels) on the right.

### Build log

- Each task log is a `<details open>`, so it can be collapsed. Its `<summary>` is the task name; the "setup"
  summary is in muted text.
- Each log is a 2-column table:

  ```css
  .table-code { background-color: #333; overflow-x: scroll }
  td:first-child { text-align: right; border-right: 1px solid #888 }  /* line numbers, links #aaa */
  ```

  The second column is a `<pre>` in white monospace. Every line number is an anchor (`#build-23`), so a line can
  be linked.
- ANSI colours are converted server-side (ansi2html, "mint-terminal" scheme).
- The setup log lines carry a prefix (`[#1960055] 2026/12/10 13:29:59 …`). Task logs are raw output with the
  `+ cmd` trace from `set -x`.
- The page ends with a full-width alert: "Build complete: **failed** 3 hours ago (took 28 seconds)". It is red for a
  failure and green for a success.

### Job list (builds)

- Each job is an `.event` box: a `#f8f9fa` block with no border, 0.5rem padding and a 0.5rem gap between boxes.
- The first row has `#id` in h3 size, then the tag path in `small`, then "3 hours ago ✓ success" floated right.
  The `title` attribute holds the exact UTC time.
- The second row is the note: commit subject, short hash and author.
- The third row is a run of task statuses, `✓ build ✓ test ✓ gofmt`. **This compact task strip is the most
  reusable idea for muelle's jobs.**
- A search box with example syntax sits above the list (`status:failed image:bsd tags:sr.ht`).

### Pagination

- A three-column row: "prev" button, "1 / 2387" in the centre, "next ▸" button (`btn-default`). There are no
  page numbers.

### Lists with metadata on the right

- On lists.sr.ht, each row's title link sits on the left. On the right are author, a clock icon with a relative
  time, a reply icon with a count, and a person icon with a participant count, all in small muted text.

### Ticket table

- todo.sr.ht's ticket table is a CSS grid with columns `auto 1fr auto auto auto` and 1px `#ced4da` cell borders.
  The columns are `#id`, title with labels, updated, submitter and comment count.
- Rows stripe alternately with a faint grey.
- Labels are small rectangles with a 1px black border and colours chosen by the user, set as inline styles.

### Cards on the hub, man and register pages

- These are `.event` boxes with an h3 that has an underline. A full-width button sits at the bottom: primary blue
  for the main action, grey `btn-default` for the rest.

### Repo summary

- Recent commits are shown as `.event` boxes: hash link, author, relative time in `small` on the right, and the
  subject in monospace.
- To the right are a "refs" column and a "clone" column made of `dl`-like label and value pairs.

### Refs page

- Each tag is an event box. Its header has the tag name, the time, and small links (`.tar.gz ▸ .zip ▸ browse ▸
  log ▸`).
- Below the header the annotation sits in a `pre`.
- **This maps directly to muelle's "releases" list.**

### Flash and info messages

- Bootstrap `.alert` boxes with no radius and 0.5rem padding.
- Info (teal pastel) holds guidance such as "Please review our etiquette". Danger and success are used for
  outcomes.

### Error and empty pages

- The 404 is just h2 "404 Not Found", one sentence, and an "Index" link.
- "Page disabled due to load" is an h3 and one paragraph in the centre column.
- Empty states are plain sentences such as "You need to log in to submit tickets." There are no illustrations.

### Confirmations (from templates and from memory)

- Destructive actions go to a dedicated GET page that explains the consequence, followed by a POST form with a
  `btn-danger`. Builds has one: `secret_delete.html`.
- Cancelling a running build is an inline `btn-danger btn-block` inside a `<form method=POST>` with a CSRF token.
- There are no modals and no JS confirmations.

### Environment banner

- A full-width bold strip at the top of the page: red `#cc0022` for production (shown to admins) and green
  `#228800` otherwise.
- Muelle could use it to show which host or environment the operator is on.

## What muelle could take from it

### Overall approach

- **Copy the approach, not Bootstrap.** About 95% of the 125 KB is Bootstrap code the pages never use. The visible
  design system is roughly:
  - a system font at 16px with line height 1.5;
  - underlined blue links;
  - `#f8f9fa` boxes;
  - `#ddd` tab strips;
  - 0-radius buttons with a 1px dark border;
  - a `#333` log table;
  - three status colours.

  That fits in a stdlib-served, hand-written CSS file of a few KB, with CSS custom properties for the light and
  dark palettes.
- Keep **`prefers-color-scheme` dark mode** as a small override block, the way sr.ht does with `dark.scss`.
- Keep **no JS by default**. Use `<details>` for collapsible log steps, `<meta http-equiv=refresh>` (or htmx
  polling) only while a job is running, and anchor links for "go to bottom".

### Mapping to muelle screens

**Dashboard (around 10 sites)**

- One `.event`-style box per site, or a todo.sr.ht-style grid table.
- Box header: site name as a link, kind (static or WordPress) in `small`, and on the right the prod release plus
  a status word with an icon (`✓ healthy`, `✗ check failed`).
- Second line: a compact strip of the latest job's steps or checks, `✓ build ✓ deploy ✓ smoke`, like the builds
  list.

**Site page**

- `header-tabbed` with the site name as the h2. Tabs: `overview slots releases backups inventory updates checks
  cache`.
- A header extension bar for the domain and kind.
- On the overview tab: a sidebar `dl` (Kind, Prod release, Next, Last backup, Last deploy) and a main column of
  recent events.

**Releases**

- Copy the refs page: an event box per release with the id, time and small action links (`promote ▸ diff ▸ log
  ▸`), and a `pre` holding the release notes or commit list.
- Slots (prod, next, previews) as the right-hand column, like "Branches": a name, the release it points at, and
  two buttons.

**Jobs list**

- Copy the builds job list directly: `#id`, the target path (`site/slot/action`), relative time with the exact time
  in `title`, a status word, and a strip of step icons.
- A search or filter input that takes `status:failed site:foo` terms, and "prev / 1 of N / next" pagination.

**Job page**

- Copy builds' job page.
- Left column: a big status line, a metadata `dl` (Site, Action, Triggered by, Created, Updated, Duration), a
  steps table with a status icon, the name and "view log »", sticky "go to bottom/top", and the action buttons
  ("Re-run", "Cancel" while running).
- Right column: one `<details open>` per step, holding a dark log table with anchored line numbers.
- Footer: an alert, "Job complete: **failed** … (took 28 s)".
- Auto-refresh only while running.

**Alerts and audit log**

- A lists.sr.ht-style row list: a title on the left and muted metadata (who, when, site) on the right.
- Or a plain grid table with 1px borders. Statuses go in coloured words, not pills.

**Destructive actions with double confirmation**

- Follow sr.ht: a GET confirmation page that states what will happen. For the second confirmation, make the
  operator type the site name. Finish with a POST `btn-danger` behind a CSRF token. No modals.

**Forms and login**

- Narrow centred column, label above input, 0-radius inputs with `#888` borders, and the primary button
  right-aligned with a caret.

**Errors and empty states**

- One heading, one sentence and a link back, exactly like the 404 page.

**Environment or host banner**

- A thin coloured full-width strip when not on production, or to name the host being managed.

### What to avoid

- **Importing Bootstrap.** It is the bulk of the bytes, and keeping its `!important` utility classes in check is
  awkward (`dark.scss` complains about this in a comment). Write the roughly 15 rules muelle needs by hand.
- **Underlining every link in dense tables.** On the todo tracker every title, id and user is underlined, which is
  noisy. sr.ht itself drops the underline inside event and heading links. Pick one rule per context.
- **User-chosen garish colours with black borders**, like the todo labels. Muelle has fixed statuses, so use a
  small fixed palette.
- **`font-family: sans-serif` taken literally.** Its rendering varies by OS (Liberation or DejaVu on Linux,
  Helvetica on macOS). Pick deliberately; `system-ui` or that same plain stack are both fine. Do not add webfonts.
- **Inline logs with no size cap.** A 123 KB HTML page for a small job is acceptable, but cap it the way sr.ht does
  (last N KiB plus a download link).
- **Relying on colour alone.** sr.ht pairs every status colour with an icon and a word (`✗ failed`). Keep that
  pairing.
- **A mobile layout that stacks tabs into full-width grey rows.** The tracker's tabs take up half the screen on
  mobile. For muelle, let the tabs scroll horizontally or wrap inline.
