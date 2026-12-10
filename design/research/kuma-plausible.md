# Uptime Kuma and Plausible: research notes

Researched 2026-12-10. Screenshots are in `shots/kuma-plausible/`, at 1440x900 unless the name says
`-mobile` (390x844) or `-full` (full page).

## Summary

- **Uptime Kuma** (2.x) is a Vue 3 single-page app on a re-themed **Bootstrap 5.1.3**. It uses a mint
  primary (`#5cdd8b`), pill shapes everywhere (`border-radius: 50rem` on buttons, inputs and badges) and
  large soft "floating" cards (`box-shadow: 0 15px 70px #0000001a`). The layout is a fixed monitor list on
  the left and a detail pane on the right.
- Its one great idea is the **heartbeat bar**: a row of rounded vertical ticks, one per check, coloured
  by status, newest on the right, with light-tinted ticks for slots that have no data yet. It also shows a
  coloured `%` pill next to each name. The rest is generic: big headings, a lot of air, and a
  toast-heavy, chatty interface.
- **Plausible** is a server-rendered Phoenix shell with a React dashboard, styled with **Tailwind v4.1.12**.
  It uses a zinc grey scale, an indigo accent, the system UI font, a single 1088 px column, white cards
  (6 px radius) on a `gray-50` page and a hairline border.
- Plausible's strengths are a **top stats row** (uppercase 12 px labels, about 19 px semibold values and a
  small coloured delta arrow), one clean SVG area chart, and **breakdown panels**. Each panel row is a
  32 px line with a faint proportional background bar behind the label and the number right-aligned.
- Density stays readable because there are only three type sizes (12, 14 and about 19 px), everything is
  grey except data, rows are fixed at 32 px, and a panel never shows more than 9 rows. "Details" opens a
  full sortable table in a modal.

## Pages visited

### Uptime Kuma (`https://demo.kuma.pet/start-demo`)

The demo creates a temporary empty instance. I went through the setup myself: chose SQLite, created an
admin, then added 5 HTTP monitors on a 20 s interval. They point at public endpoints: one up, one always
returning 500, one slow, one flaky and one static page.

| Page | Screenshot |
|---|---|
| `/setup-database` (first-run) | `shots/kuma-plausible/kuma-setup-database.png` |
| `/dashboard`, empty state | `shots/kuma-plausible/kuma-dashboard-empty.png` |
| `/dashboard` with monitors (Quick Stats and the important-events table) | `shots/kuma-plausible/kuma-dashboard.png` |
| `/dashboard/5`, monitor detail (heartbeat bar, stats, ping chart, events) | `shots/kuma-plausible/kuma-monitor-detail.png`, `kuma-monitor-detail-full.png` |
| `/dashboard/2`, monitor that is down | `shots/kuma-plausible/kuma-monitor-detail-down.png` |
| Monitor detail, dark theme (`prefers-color-scheme: dark`) | `shots/kuma-plausible/kuma-monitor-detail-dark.png` |
| Delete confirmation modal | `shots/kuma-plausible/kuma-delete-confirm.png` |
| `/add`, add-monitor form | `shots/kuma-plausible/kuma-add-monitor.png`, `kuma-add-monitor-full.png` |
| `/settings/general`, `/appearance`, `/notifications` | `shots/kuma-plausible/kuma-settings-general(-full).png`, `kuma-settings-appearance.png`, `kuma-settings-notifications.png` |
| `/maintenance` (empty) and `/add-maintenance` (with an error toast) | `shots/kuma-plausible/kuma-maintenance.png`, `kuma-maintenance-add.png` |
| `/manage-status-page` (empty), status page editor, public `/status/sites` | `shots/kuma-plausible/kuma-status-pages.png`, `kuma-status-page-edit.png`, `kuma-status-page.png` |
| Mobile: dashboard and monitor detail | `shots/kuma-plausible/kuma-dashboard-mobile.png`, `kuma-monitor-detail-mobile.png` |

### Plausible (`https://plausible.io/plausible.io`, public dashboard)

| Page | Screenshot |
|---|---|
| Dashboard, 28-day view | `shots/kuma-plausible/plausible-dashboard-desktop.png`, `-desktop-full.png` |
| Lower panels: map/countries, browsers/OS/devices, goals | `shots/kuma-plausible/plausible-panels-locations-devices.png`, `plausible-panels-goals.png` |
| Chart hover tooltip | `shots/kuma-plausible/plausible-chart-tooltip.png` |
| Date picker (with keyboard shortcuts) | `shots/kuma-plausible/plausible-date-picker.png` |
| Filter menu | `shots/kuma-plausible/plausible-filter-menu.png` |
| Filtered view (`?f=is,source,Google`), filter chip | `shots/kuma-plausible/plausible-filtered.png` |
| Realtime (`?period=realtime`) | `shots/kuma-plausible/plausible-realtime.png` |
| Details modal (`/plausible.io/sources`): full sortable table with search | `shots/kuma-plausible/plausible-details-modal.png` |
| Mobile | `shots/kuma-plausible/plausible-dashboard-mobile.png`, `-mobile-full.png` |
| Dark (forced the `.dark` class, since the public page has no toggle) | `shots/kuma-plausible/plausible-dashboard-dark-forced.png` |

## Stack and code findings

### Uptime Kuma

- **Framework:** Vue 3 SPA (vue-router, vue-i18n, vue-multiselect, socket.io for live updates) with
  Chart.js v4.2.1 for the ping chart. Nothing renders without JS: the whole app runs over a websocket.
- **CSS:** one Vite bundle of 321,888 B raw and 47.8 KB gzipped, plus 1.3 KB for PingChart. Most of it is
  **Bootstrap v5.1.3**, recompiled with `$primary: #5cdd8b` and pill radii. Components use Vue scoped
  styles (`[data-v-xxxx]`). The JS is 2.19 MB raw and 597 KB gzipped, plus a 184 KB lazy chunk for the
  chart.
- **Font:** Bootstrap's system stack (`-apple-system, BlinkMacSystemFont, Segoe UI, Roboto, ...`), with no
  web fonts. Body text is 16 px with color `#212529`. Headings are large: page titles are about 32 px and
  stat labels about 24 px. Badge text is tiny, about 11 px bold.
- **Palette** (from hex frequency in the CSS):
  - primary/up `#5cdd8b` (55 uses), with a lighter `#7ce8a4` and tint `#e7faec`
  - down `#dc3545`, pending `#f8a306`, maintenance `#1747f5`
  - text `#212529`, muted `#6c757d`, borders `#dee2e6`
  - dark theme: page `#090c10`, cards `#0d1117`, header `#161b22`, text `#b1b8c0`, plus `#1d2634` and
    `#070a10`
  - an empty beat is `#f0f8ff` in light mode and `#848484` in dark mode
- **Radii:** `50rem` (26 uses, pills), `10px` on cards, `4px` and `5px` in a few places.
- **Shadows:** a heavy, diffuse `.shadow-box{box-shadow:0 15px 70px #0000001a;padding:10px;border-radius:10px}`.
- **Dark mode:** a `.dark` class on body, set from Settings > Appearance (Light, Dark or Auto, where Auto
  follows `prefers-color-scheme`). It is a complete theme, GitHub-dark-like. The same page also offers
  options for the heartbeat bar's look ("Normal, Bottom, None") and for elapsed-time labels.
- **Heartbeat bar:** in 2.x it is a `<canvas class="heartbeat-canvas">` with an aria-label such as
  `"Heartbeat history: 13 checks, 0 up, 13 down"`, `role="img"` and `tabindex=0`. The component's data is
  `beatWidth:10, beatHeight:30, hoverScale:1.5, beatHoverAreaPadding:4`.
  - The number of beats (`maxBeat`) is computed from the container width, and the bar is left-padded with
    empty beats so the newest one is always flush right.
  - New beats slide in with `transform: translateX(...)`.
  - The list rows use a smaller size, about 5x16 px ticks.
  - The tooltip gives the time and message, and "3m ... now" labels sit under the bar.
- **Responsive:** Bootstrap breakpoints (576/768/992/1200/1400). On mobile the left list disappears and
  an app-like bottom tab bar appears (Home, List, Add, Settings). The stats grid becomes label/value rows.

### Plausible

- **Stack:** Phoenix (Elixir) renders the HTML shell; `app.js` (75 KB gzipped) carries the LiveView/phx
  hooks. The dashboard is a React + react-router SPA in `dashboard.js` (1.1 MB raw, 361 KB gzipped). The
  main chart is a custom **SVG** 1060 px wide, not a canvas. The map is also SVG.
- **CSS:** a single **Tailwind v4.1.12** build of 190 KB raw and 28 KB gzipped, made of utility classes
  only, with no component CSS. The theme tokens are standard Tailwind v4 in **oklch**: `--spacing:.25rem`;
  `--text-xs:.75rem … --text-2xl:1.5rem`; and `--radius-sm:.25rem`, `-md:.375rem` (cards use 6 px) and
  `-lg:.5rem`.
- **Greys:** `gray-*` is aliased to **zinc** (`--color-gray-50: var(--color-zinc-50)`), with custom
  in-between steps: `--color-gray-75:#f7f7f8`, `--color-gray-150:#ececee` and `--color-gray-750:#323236`.
  - body text is `oklch(.274 .006 286)` (zinc-800, about `#27272a`)
  - headings and labels are zinc-900, about `#18181b`
  - column headers are zinc-500, about `#71717a`
  - the page is gray-50 (`oklch(.985 0 0)`, about `#fafafa`) with white cards
- **Accent:** indigo, from indigo-500 to 600 (`oklch(.511 .262 277)`, about `#4f46e5`). The chart line and
  the Sign up button use it; nothing else does.
- **Bar tints** behind breakdown rows (each with a `-100` hover): sources `bg-blue-50`, pages
  `bg-orange-50`, browsers green-50, goals red-50. In dark mode they become `gray-500/15`. Deltas use
  emerald and red.
- **Font:** `ui-sans-serif, system-ui, sans-serif` with no web font. Measured on the page:

  | Element | Size and weight |
  |---|---|
  | Stat label | 12 px, 600, uppercase |
  | Stat value | 19.2 px, 600 |
  | Delta | about 12 px, with an arrow glyph |
  | Panel tab | 12 px, 600, uppercase; the active one gets a 2 px underline |
  | Column header | 12 px, 500, zinc-500 |
  | Row label | 14 px, 400 |
  | Row number | 14 px, 500 |
  | Row height | 32 px |
  | Panel | 9 rows, then "details" |

- **Dark mode:** a full `dark:` variant through a `.dark` class: 614 `.dark` and 361 `:where(.dark`
  selectors, with `body.bg-gray-50 dark:bg-gray-950`.
- **Responsive:** a centred container about 1088 px wide. The panels form a 2-column grid that collapses
  to 1 column, and on mobile the top stats wrap to a 2-column grid.

## Layouts and components inventory

| Component | Uptime Kuma | Plausible |
|---|---|---|
| Navigation | Top bar: logo, "Status Pages", "Dashboard" (active one becomes a filled green pill), avatar menu. A persistent left list of monitors with filters (Status, Tags, search) and bulk-select checkboxes | No app nav on the public page. A site header row: favicon, domain, a live "● 154 current visitors" dot, then Filter, date-range button and kebab menu on the right |
| Page header | Large H1 (for example "Flaky random #5" with a muted id), URL as a green link, then an action pill group: Pause, Edit, Clone, Delete (red) | The site header row itself; no H1 |
| Summary numbers | "Quick Stats" card: Up/Down/Maintenance/Unknown/Pause, large labels with coloured numbers. On the detail page: Response (current), Avg, Uptime 24h/30d/1y, Cert expiry, Domain expiry, each with a muted parenthetical sublabel | Top stats row: 6 cells separated by 1 px vertical rules. The selected metric gets a gray-100 background and drives the chart. Each cell shows a value and a delta arrow with % |
| Status markers | Heartbeat bar ticks; uptime % pill (green or red; red when below 100% in the recent window); `Up` and `Down` badges; a large status pill ("Up" or "Down") on the detail page | A green live dot; delta arrows ↗ ↘ in emerald or red |
| Charts | Chart.js area chart, green fill, with downtime shown as full-height red bands. A "Recent" range dropdown | SVG line plus very light gradient area, sparse axis labels, a dashed hover rule, and a tooltip card that says "Click to view day / Right click to pin" |
| Tables | Bootstrap `table` with bold headers, used for important events and per-monitor events. Message column in plain text | Breakdown panels (two columns of label and number, with proportional tint bars). The modal table has sortable headers ("Visitors ↓"), zebra rows, `/` to search, and numeric columns aligned right |
| Tabs | Vertical settings sub-nav (active item gets a green left border and a tint) | Uppercase 12 px tabs inside the panel header (CHANNELS / SOURCES / CAMPAIGNS ▾), active one underlined, an expand icon on the right |
| Forms | Two-column card (General and Advanced on the left; Notifications, Proxy and HTTP options on the right). Label on top, pill inputs, help text under fields in muted 14 px, a sticky Save button. Very long | Not seen (public dashboard) |
| Filters | Dropdown pills plus a search field above the list | A Filter menu with icons and submenu chevrons. Clicking any breakdown row adds a filter, shown as a segmented chip `Source │ is │ Google │ ×`, plus `+` and a trash icon. Filters live in the URL (`?f=is,source,Google`) |
| Date range | n/a | A dropdown with single-key shortcuts shown as `<kbd>` (D, E, R, H, W, F, N, M, P, Y, L, A, C, X) |
| Confirmations | Bootstrap modal "Are you sure want to delete this monitor?", Yes (red) / No (grey), blurred backdrop. Single confirm, no typed confirmation | n/a |
| Flash/toasts | Bottom-right coloured toasts for every state change; errors persist (`-1` timeout) | None seen |
| Empty states | One centred line in a card: "No Monitors, please add one", "No Maintenance", "No status pages", "No important events" | Spinners while panels lazy-load on scroll |
| Public status page | A big "Partially Degraded Service" banner with an icon, a "Services" group with a heartbeat bar per monitor and "3m … now" labels, a footer with last updated time and a refresh countdown | n/a |

## What muelle could take

### From Uptime Kuma

1. **Heartbeat bar for check history.** This is the single most reusable idea. On the dashboard, each site
   row gets a strip of the last N checks: green for ok, red for fail, amber for slow or degraded, blue for
   maintenance or deploy, and a light tint for no data. It shows recency and flapping at a glance, in
   about 120 px. For muelle it can be **server-rendered**: an inline SVG of `<rect>`s, or a flex row of
   `<span>`s, each with a `title=` tooltip giving the time and message. No canvas or JS is needed.
   - Keep newest on the right and pad the left with empty ticks, so rows with fewer checks still line up.
   - Keep the aria-label summary ("24 checks, 23 ok, 1 failed").
   - Use the same strip for backup runs (one tick per night) and for update and deploy jobs on the site
     page.
2. **Uptime % pill before the name** in the site list: a cheap, scannable number. muelle should use a
   plain coloured number or a small square, not a fat pill.
3. **The windowed stats strip on the detail page:** current, average, 24h/30d/1y, cert expiry and domain
   expiry. Cert expiry with "55 days" fits muelle's per-site checks (ACME certificates), and so does
   "last backup: 14 h ago".
4. **Downtime as red bands on the response-time chart.** If muelle plots response time or cache hit ratio,
   failed periods can be shaded rectangles behind the line instead of separate markers.
5. **Important-events table** (name, status, time, message), filtered to state changes only. It maps to a
   muelle alerts and audit view: show transitions, not every check.
6. **Public status page structure** (overall banner, grouped services, one bar each, "last updated"), if
   muelle ever exposes a read-only status view.

### From Plausible

1. **Top stats row as the host summary.** Six cells across the top of the dashboard, for example: sites up
   9/10, failing checks, pending updates, last backup age, disk free, jobs running.
   - Use the same typography: 12 px uppercase label, about 19 px semibold value, an optional small delta
     or sub-line in muted grey, and 1 px separators between cells.
   - Clicking a cell selecting what the chart below shows is optional. Even static, it is the best compact
     "host health" header.
2. **Breakdown panels with tint bars** for cache metrics: bypass reasons (cookie, query string, POST,
   logged-in), top uncached paths, status codes, top user agents and bytes by path.
   - The proportional background bar is just `width: N%` on an absolutely positioned div behind the
     label, rendered by the server. It turns a list into a bar chart with no charting library.
   - Cap each list at 9 rows with a "details" link to a full sortable table page (a real page instead of
     Plausible's modal).
3. **Click a row to filter**, with filters stored in the URL (`?f=reason,cookie`). This works as plain
   links for logs, jobs and audit: clicking a site, kind or status narrows the list, and an active filter
   chip (`site │ is │ blog.test │ ×`) shows what is applied.
4. **The period selector with `<kbd>` shortcut hints.** A server-rendered list of links (24h / 7d / 30d)
   gives most of the value. Single-key shortcuts are optional sugar.
5. **A grey-only palette with one accent.** Status colours appear only on data (ticks, deltas, bar
   tints). This is the discipline the maintainer likes. Plausible's choices to copy:
   - a zinc grey scale
   - three type sizes
   - 12 px uppercase column and tab labels
   - right-aligned numeric columns with consistent abbreviation (`18.2k`)
   - 32 px rows
6. **The area chart style**: thin line, very faint fill, about 5 y gridlines, sparse x labels and a hover
   rule. Plausible draws it as SVG, so muelle can draw an equivalent static SVG in Python (response time,
   requests, cache hit %) without a JS chart library.
7. **The live dot** ("● 3 jobs running") next to the host name in the header. It is a small, honest
   activity signal.

## What to avoid

### Uptime Kuma

- The pill-shaped everything (buttons, inputs, badges), the huge diffuse shadows and the mint brand
  colour on every button. This is the "friendly SaaS" look the maintainer dislikes.
- Oversized type: about 24 px stat labels, about 32 px page titles and a 60 px status pill. They waste
  space on a read-mostly operator tool.
- The permanent two-pane layout with a fixed-height scroll list on the left. It works for 5 monitors but
  is wasted width on detail pages. muelle's roughly 10 sites fit in a simple table on the dashboard.
- Toasts for every state change (errors never time out). muelle should use one flash message after an
  action and put history in the alerts and audit pages.
- A single "Yes / No" confirm for delete. muelle needs its double confirmation (for example, typing the
  site name) on a separate page or form, not a modal.
- The very long single forms with Advanced settings mixed in. In muelle most configuration comes from Nix
  options anyway; the UI should show it read-only.
- A websocket-driven SPA that is blank without JS, with 600 KB gzipped of JS and 48 KB gzipped of CSS
  for what is mostly lists.

### Plausible

- The SPA cost (361 KB gzipped of React for the dashboard) and lazy-loaded panels with spinners. Every
  muelle panel should arrive in the first HTML response.
- Modals for details. Use a real URL and page, which also keeps the back button and links working.
- Brand favicons per row (source logos). They are noisy and do not apply to muelle. Use text only, or a
  monospace kind tag.
- Coloured tint bars per panel type (blue, orange, green, red) are pleasant but unnecessary for muelle.
  One neutral grey bar colour, with status colours reserved for status, fits the sr.ht minimalism better.
- The marketing footer and the CTA block under the dashboard. They do not apply, but they show how fast
  the page loses its tool feel once marketing is added.

## Quick spec suggestions distilled for muelle

- **Heartbeat strip:** 24–48 ticks, each 4–6 px wide and 14–16 px tall, with a 2 px gap and 1–2 px
  radius (not pills). Colours: ok uses a muted green, fail red, degraded amber, maintenance blue and no
  data a light grey. Each tick carries a `title` attribute.
- **Stats row:** 12 px uppercase label in grey-600, value at 18–20 px weight 600 with `tabular-nums`
  (Plausible does not set it; muelle should), sub-line at 12 px grey-500, and 1 px grey-200 dividers.
- **Breakdown row:** 32 px tall, 14 px text, a bar at `width: calc(N%)` in a neutral grey-100 behind the
  label, and the number right-aligned at weight 500. Show at most 9 rows plus a "more" link.
