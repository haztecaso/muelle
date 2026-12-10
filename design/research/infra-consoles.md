# Infra product consoles: Tailscale, Supabase, Neon, Axiom

Research for #55 (muelle web UI). All four consoles need a login. What I looked at: real product
screenshots published in their docs, blogs and marketing pages; the public docs and marketing sites;
their CSS; and Supabase Studio's source code, which is open (`supabase/supabase`, `apps/studio`).

## Summary

- These are the modern "developer cloud" consoles: React/Next SPAs styled with Tailwind, Inter or
  Geist type, mostly dark themes, and one bright brand accent each (Tailscale blue/red, Supabase
  green `#3ecf8e`, Neon green `#00e599`, Axiom orange).
- Tailscale is the closest to muelle. It is light, warm grey and uses top tabs, with a plain
  machine table where every row has a status dot and a "last seen" date.
- Axiom is the best reference for logs. The stream is monospace, one event per row, with a coloured
  edge bar per severity, a filter-chip bar and a key/value side panel for the selected event.
- Neon's branches page is the same idea as muelle's slots: a list showing parent, state pill and
  "last active", and a detail page made of a grid of label/value facts.
- Supabase is the most "generic SaaS" of the four: icon rail, second sidebar, cards everywhere,
  green buttons. Its backups/restore flow still has a useful destructive-action pattern.

## Pages visited and screenshots

The screenshots are in `shots/consoles/`. Headless Chromium captured the pages at 1440x900, and
`*-img-*` are product images downloaded from the vendors' own sites.

| File | Source |
|---|---|
| `tailscale-home.png` | https://tailscale.com |
| `tailscale-kb-machines.png` | https://tailscale.com/kb/1103/exit-nodes (KB layout) |
| `tailscale-img-filter-machines.png` | Machines list, from https://tailscale.com/docs/features/access-control/device-management/how-to/filter |
| `tailscale-img-machine-details.png` | Machine detail, from https://tailscale.com/docs/concepts/machine-names |
| `tailscale-img-access-controls.png` | Console top nav and ACL table (dark), from https://tailscale.com/blog/visual-editor-ga |
| `supabase-img-logs-explorer.png` | Logs explorer, from the supabase.com/blog launch-week-7 observability post |
| `supabase-img-backups-pitr-dashboard.png`, `supabase-img-backups-pitr-confirmation-modal.png`, `supabase-img-backups-pitr-calendar-view.png` | https://supabase.com/docs/guides/platform/backups |
| `supabase-img-cpu-report.png` | https://supabase.com/docs/guides/telemetry/reports |
| `supabase-img-table-editor-light.png`, `supabase-img-sql-editor-dark.png` | https://supabase.com/database |
| `neon-home.png`, `neon-home-mobile.png` (390x844) | https://neon.com |
| `neon-docs-branching.png` | https://neon.com/docs/introduction/branching |
| `neon-img-branches_all_list.png`, `neon-img-create_branch.png` | https://neon.com/docs/manage/branches |
| `neon-img-restore-backup.png`, `neon-img-branch-restore.png` | https://neon.com/docs/guides/branch-restore |
| `neon-img-monitor-cpu.png` | https://neon.com/docs/introduction/monitoring-page |
| `axiom-home.png` | https://axiom.co (hero with a console mock) |
| `axiom-docs-stream.png` | https://axiom.co/docs/query-data/stream |
| `axiom-img-event-stream-1.png`, `axiom-img-event-slideout-1.png`, `axiom-img-filtering-1.png`, `axiom-img-stream-severity-edge-bars.png`, `axiom-img-choose-a-dataset-1.png` | Axiom docs, Stream page |

Some captures came out empty because the page renders only after JS or under a cookie banner:
the Supabase home page and the Tailscale mobile page. I deleted those.

## Stack and code findings

| | Tailscale | Supabase | Neon | Axiom |
|---|---|---|---|---|
| Framework | Next.js, Tailwind v3.4.1 (marketing/KB) | Studio: TanStack Start/Router + React, Tailwind v4.2, Radix (`radix-ui`), **shadcn** (`components.json`, baseColor gray, CSS vars), lucide icons, react-data-grid, Monaco, Recharts; 129 runtime deps | Next.js, Tailwind | Next.js, Tailwind (marketing); docs on a hosted docs platform |
| CSS (docs page) | 208 KB in 2 files, 18 script tags | 419 KB in 4 files, 34 scripts | 567 KB in 3 files, 41 scripts | 46 KB docs / 278 KB marketing |
| Sans font | Inter | Inter (Studio `--font-family-body: Inter`); Manrope on marketing | Inter, plus IBM Plex Sans | Geist |
| Mono font | custom "MDIO", SF Mono stack | Source Code Pro | Geist Mono | Berkeley Mono |
| Palette | warm greys `#f9f7f6` `#eeebea` `#dad6d5` `#706e6d` `#2e2d2d` `#1f1e1e`; blue `#4b70cc`; red `#b83838` | dark `#1c1c1c` `#171717` `#232323` `#ededed`; brand `#3ecf8e`; amber `#ffb224`; destructive hsl(10 78% 54%) | `#0c0d0d` `#131415` `#18191b` `#242628` `#303236` `#494b50` `#797d86` `#c9cbcf` `#e4e5e7`; brand `#00e599` | `#0a0a0a` `#121212` `#262626` `#737373` `#e5e5e5` `#fafafa`; accent orange (~`#ff7037`) |
| Theme | console has light and dark | dark by default, light available | dark | dark by default, light docs |
| Radius | small (4-6px), pill tags | 2/4/8/16px tokens | 4-8px, pill status | 4-6px |

Supabase Studio tokens worth noting: `--datatable-rowheight: 28px` and `--input-sm-height: 28px`. The
data grid is dense even though the chrome around it is not.

## Layouts and components inventory

### Tailscale admin console
- **Navigation:** one horizontal row of top tabs with icons: Machines, Apps, Services, Users,
  Access controls, Logs, DNS, Settings. There is no sidebar. The account sits top left, and
  Download/Support/Docs links sit top right.
- **Page header:** a big H1 ("Machines") with no subtitle.
- **Machines list** (`tailscale-img-filter-machines.png`):
  - A search box that takes a query language (`attribute:tailscale-ssh managedby:server version:<1.26.2`).
  - Removable filter chips below the search box, and a count pill ("2 machines").
  - The table has uppercase small-caps column headers (MACHINE, ADDRESSES, VERSION, LAST SEEN)
    and only hairline row separators.
  - Each row has a bold name, tag pills (`tag:server`), and flat label badges ("Expiry disabled"
    on grey, "SSH" on green).
  - The last-seen column shows a green dot with "Connected", or a grey dot with a date.
  - Row actions sit behind a `•••` menu.
- **Machine detail** (`tailscale-img-machine-details.png`): an H2 with one plain-sentence
  description ("Used to debug connection issues"). Below it is a boxed two-column label/value list
  with grey labels and inline "Copy" links.
- **ACL editor:** sub-tabs under the page title ("General access rules", "Tailscale SSH", "Tests",
  "Groups"...), a compact table with expandable rows, and a primary "Add rule" button.

### Supabase Studio
- **Navigation:** a narrow icon rail on the left, a second sidebar with section items, a breadcrumb
  (org / project) at the top, and Help/Feedback/bell buttons.
- **Logs explorer** (`supabase-img-logs-explorer.png`):
  - Toolbar: search, time presets ("Last hour", "Custom"), Refresh with a count of new events,
    segmented filters (Status, Product, Method), and "Explore via query".
  - A histogram of logs over time sits above the list.
  - Rows are monospace: timestamp, status code chip (grey, amber for 304), method, truncated path.
    The selected row is outlined in green.
  - The right panel shows key/value pairs, then highlighted JSON with line numbers.
  - "Load older" pagination at the bottom.
- **Backups** (`supabase-img-backups-pitr-dashboard.png`):
  - Tabs: "Scheduled backups" / "Point in Time".
  - A card states the retention period in one sentence.
  - Large display numbers for "restore available from / latest restore at".
- **Restore confirmation** (`supabase-img-backups-pitr-confirmation-modal.png`):
  - A review modal restates the exact target timestamp in large type.
  - An amber callout reads "This action cannot be undone, not cancelled once started" and spells
    out the consequences.
  - The confirm button names the action: "I understand, begin restore".
- **Reports:** chart cards with a big current value, a time-series chart, a tooltip and a legend.

### Neon console
- **Branches list** (`neon-img-branches_all_list.png`):
  - The title carries the count ("3 Branches"), with a breadcrumb "All projects / myproject" under it.
  - A full-width search and a "New Branch" button.
  - Columns: Branch, Parent, Compute, Primary compute, Storage, Created by, Compute last active.
  - Child branches get a `↳` icon, and the root branch has a "Default" outline pill.
  - Status pill with a dot: "● Active" (green) / "● Idle" (grey).
  - Relative times ("now", "An hour ago"), and a kebab menu per row.
- **Branch detail** (`neon-img-restore-backup.png`):
  - A back arrow and the branch name as the title; "Create branch" and a "More ▾" menu on the right.
  - A grid of fact boxes with uppercase labels (ID with copy, CREATED with full timestamp and
    offset, DATA SIZE, COMPUTE TIME...).
  - A last row of facts: PARENT BRANCH, BRANCHING POINT, LAST DATA RESET, and the action link
    "Reset from parent".
- **Create branch modal** (`neon-img-create_branch.png`): one explanatory sentence, labelled
  fields, radio options with a one-line description each, and Cancel/Create buttons.
- **Monitoring** (`neon-img-monitor-cpu.png`): chart cards with an uppercase legend and a crosshair
  tooltip whose values are in monospace.
- **Diagrams** (`neon-img-branch-restore.png`): a branch timeline drawn in monospace, showing a
  restore from a past timestamp and the backup branch it leaves behind.

### Axiom
- **Navigation:** top tabs (Query, Stream, Dashboards, Monitors, Datasets), a breadcrumb
  "Stream / dataset ▾ / …", and on the right star, "Live ▾", refresh and pause.
- **Dataset list** (`axiom-img-choose-a-dataset-1.png`):
  - The table is all monospace: name with description under it, events, data, fields `75/4096`,
    retention, created.
  - Muted numbers; one hairline per row.
- **Event stream** (`axiom-img-event-stream-1.png`):
  - Two columns, `_time` and "Raw Data". The data is monospace with **bold keys** and plain
    values, wrapped.
  - Each row starts with a small vertical edge bar.
- **Severity edge bars** (`axiom-img-stream-severity-edge-bars.png`): a 3px left bar on the row,
  orange for warn and red for error, with no row background change. A very quiet signal.
- **Filter bar** (`axiom-img-filtering-1.png`): chips like `method == "POST"` in the expression
  syntax itself, with field type letters (S/N/B) and AND/OR groups.
- **Event side panel** (`axiom-img-event-slideout-1.png`):
  - Header: Event / timestamp, with ↑ ↓ to step through events and × to close.
  - Fields/JSON tabs and a field filter.
  - The key/value table shows type letters, and numbers are tinted green.

## What muelle could take

Mapped to muelle screens:

1. **Dashboard / site list → Tailscale machines table.**
   - One row per site: bold name, small flat badges for kind (`static`, `wordpress`) and flags.
   - A status dot plus a text state ("deployed", "failing") and a last-deploy date.
   - Uppercase small headers, hairline rows, no cards.
   - A count line ("10 sites"). This works with plain HTML tables and fits the sr.ht aesthetic.
2. **Slots (prod/next/previews) → Neon branches list.**
   - Columns: slot, parent/source (git ref), release, state pill (live/idle/stale), last active,
     size.
   - Previews indented under their parent with `↳`, and prod tagged "default".
   - Relative time with the absolute time in `title=`.
3. **Slot/release detail → Neon fact grid and Tailscale label/value list.**
   - Facts: ID with a copy link, created (full ISO timestamp with offset), source, size, last check.
   - Prefer Tailscale's two-column `<dl>` (grey labels, plain values) over Neon's boxed grid: it is
     simpler and denser.
4. **Job logs → Axiom stream.**
   - Monospace lines with a timestamp column.
   - A 3px left edge bar per line for warn/error instead of coloured rows.
   - Bold keys if logs are structured.
   - A "Live" toggle or auto-refresh only while a job runs, and "Load older" pagination (Supabase)
     rather than infinite scroll.
   - Filters as the literal expression text (`level == error`), so they can be bookmarked as URL
     query parameters.
5. **Search with query syntax (Tailscale).** A single text input that accepts `kind:wordpress
   state:failing`, parsed server-side. Removable chips are optional; muelle needs no filter builder.
6. **Destructive actions → Supabase PITR review.** Muelle's double confirmation should:
   - restate the exact target (site, slot, backup archive name and timestamp) in large monospace;
   - show a single amber/red box saying what is lost and that it cannot be cancelled;
   - label the button with the action ("I understand, restore prod"), not "OK".
   A server-rendered second page works better than a modal.
7. **Backups page → Supabase "available from / latest at".** Two big dates on top (oldest and
   newest archive) and the retention policy in one sentence, then the archive table.
8. **Small metrics charts → Neon/Supabase chart cards**, much reduced: one current value, plus a
   sparkline or inline SVG bars with a monospace tooltip/legend. No chart library.
9. **Copy (Tailscale).** One plain sentence under each section title explaining what it is for.

## What to avoid (the generic SaaS look)

- **The Supabase/shadcn kit:**
  - a left icon rail plus a second sidebar;
  - rounded cards with a soft surface tint around every block;
  - green primary buttons everywhere;
  - a dark theme by default.
  This is the look people now read as "AI-made / template SaaS".
- **Dark "glow" marketing:** Neon's CRT-noise hero, gradient banners, Axiom's macOS window chrome
  around screenshots, and "Ask AI ⌘I" floating buttons.
- **Neon's boxed fact grid with an icon per label** (calendar icon next to CREATED and so on). It
  is decorative; a plain `<dl>` carries the same information.
- **Display-size numbers** (Supabase's 40px restore dates) everywhere. Use them only where the
  number is the point, such as in a confirmation.
- **Heavy stacks:**
  - Supabase Studio has 129 runtime deps, Monaco, react-data-grid and Recharts.
  - Each docs page loads 200-570 KB of CSS and 18-41 scripts.
  - Muelle should stay with one small stylesheet, system or one self-hosted font, and optional htmx.
- **Brand-colour overuse.** The good parts of all four use colour only for state: a dot, an edge
  bar, a pill. Keep muelle neutral (Tailscale's warm greys are a good light base) and keep colour
  for ok/warn/error.
- **Modals and slide-outs as the main interaction** (Axiom side panel, Neon modal). In muelle, an
  event, job or confirmation gets its own URL and page.

Sources: [Tailscale filter devices](https://tailscale.com/docs/features/access-control/device-management/how-to/filter),
[Tailscale machine names](https://tailscale.com/docs/concepts/machine-names),
[Tailscale visual editor GA](https://tailscale.com/blog/visual-editor-ga),
[Supabase backups](https://supabase.com/docs/guides/platform/backups),
[Supabase reports](https://supabase.com/docs/guides/telemetry/reports),
[Neon branches](https://neon.com/docs/manage/branches),
[Neon branch restore](https://neon.com/docs/guides/branch-restore),
[Neon monitoring](https://neon.com/docs/introduction/monitoring-page),
[Axiom stream](https://axiom.co/docs/query-data/stream).
