# References: what the maintainer likes (round 0 result)

Source of truth for what the style comes from. Research notes: `research/*.md` (screenshots are local only).

## Direction in one paragraph

Minimalist and plain, with a strong presence of **monospace type** and **no flourishes on components**: square
boxes and buttons, 1px borders, no rounded corners, no cards, no shadows. sourcehut is the main reference for
style and layout. Hacker News gives the top bar. Plausible gives the internal layout of widgets, the page grid
and the responsive behaviour. Axiom gives the log table.

## By reference

| Reference | Verdict | Take | Leave |
|-----------|---------|------|-------|
| sourcehut | **Main reference** | Overall style; square buttons; borders; simple boxes with no radius; tabbed layout and its mobile version; column layouts; plain text mixed into pages (very simple) | Bootstrap itself (only the look matters) |
| Hacker News | Liked in part | The top bar; ultra-minimal text links in the top bar | Not the rest (7pt meta, table layout, orange) |
| Plausible | Liked in part | Internal layout of some widgets; the page grid; the responsive behaviour | The SaaS look: cards, soft radii, indigo accent, tinted bars, favicons, SPA weight |
| Axiom | Liked in part | The log tables | Dark glow, rounded controls, side panels |
| Dashboard design patterns | Wanted as **content and concepts**, not as a website | See the digest below | Its own site style |
| Miniflux | Ignore | - | - |
| Pinboard | Ignore | - | - |
| Uptime Kuma | Ugly, excluded | - | Heartbeat bar, pills, toasts, all of it |
| Neon | Ignore | - | - |
| Tailscale | Ignore | - | - |
| Supabase | Not mentioned, treated as ignored | - | - |

## Concrete things to look at again (for the rounds)

- sourcehut: `shots/srht/09-builds-job-failed-desktop.png` (job page: left column with status and metadata, right
  column with logs), `07-builds-list-desktop.png` (event boxes, compact task strip), tracker and its mobile
  version (`10-todo-tracker-*`), tab strip and breadcrumb bar, `.event` boxes, 0-radius buttons with 1px dark
  border, `#f8f9fa` panels, `#ddd` strip, `#333` log table with anchored line numbers, 404 page.
- Hacker News: `shots/minimal/hn-front.png` top bar only (links separated by `|`, current page in bold).
- Plausible: `shots/kuma-plausible/plausible-dashboard-desktop.png` and `-mobile.png` (stats row of 6 cells with
  1px vertical rules, wrapping to 2 columns; 2-column panel grid collapsing to 1; panel header with uppercase
  tabs; rows of label + right-aligned number; "details" link under 9 rows).
- Axiom: `shots/consoles/axiom-img-event-stream-1.png` (time column + monospace raw data with **bold keys**, one
  hairline per row), `axiom-img-stream-severity-edge-bars.png` (3px left bar for warn and error, no row
  tint), `axiom-img-filtering-1.png` (filter written in its own syntax).

## What this implies for the axes in `PLAN.md`

- A1 register: options are variations **inside** the sr.ht family (how much grey panel, how much border, how
  much underline), not Miniflux or HN or Pinboard.
- A2 type: monospace is a first-class option, not an accent. Compare: all-mono, sans UI with mono data, sans with
  mono only for logs and hashes.
- A6 status language: heartbeat strips are out. Remaining: word + icon (sr.ht), left edge bar (Axiom).
- A8 navigation: sr.ht tab strip and HN-style plain text links are the two candidates; the tab strip must have a
  designed mobile version (maintainer likes sr.ht's).
- A10 job and log page: sr.ht job page layout with an Axiom-style log table (monospace, bold keys, edge bars).
- A12 metrics widgets: Plausible's inner widget layout, drawn in the sr.ht style (square, no tint colours).
- Page grid and responsive rules (A4, A13): Plausible's grid and wrapping behaviour.

## Dashboard design patterns: content and concepts digest

Full notes: `research/dashboard-design-patterns.md`. Source: Bach et al., *Dashboard Design Patterns*
(IEEE VIS 2022), 42 patterns coded from 144 real dashboards.

**What it is.** A vocabulary of design decisions, in 8 groups: data information (how abstract the numbers are),
meta information, visual representation, page layout, screenspace, structure across pages, interaction, colour.
Its use is naming each decision so you can pick 2-3 candidates per step instead of reacting to whole mockups.

**Concepts worth keeping**

1. **Abstraction ladder.** The same fact can be shown as a detailed dataset, an aggregate, a derived value
   (trend), a single value, or a threshold ("good / bad"). Thresholds are the most abstract and the most
   useful for an operator: "backup stale", not just "3 days".
2. **Context for every single value.** A lone number confuses. Give it a past value, a trend or a threshold.
3. **Meta information is part of the dashboard.** Update information (age of the data) appears in 64-73% of real
   dashboards. For muelle it is mandatory: inventory snapshots have `generated_at`.
4. **Layout patterns:** stratified (top-down by importance), table (rows and columns that invite comparison),
   grouped, open. Combine stratified + table for the global dashboard.
5. **Screenspace patterns:** screenfit (all on one screen), overflow (scroll), detail on demand, parameterisation,
   multiple pages. Tradeoff model: screen space, number of pages, abstraction and interactivity cannot all be
   minimised; shrinking one forces another up.
6. **Structure across pages:** single page, parallel (the same layout repeated per facet, i.e. one page per site),
   hierarchical (drill-down: dashboard, site, job). muelle is parallel + hierarchical.
7. **Colour:** colour was the most common problem in the workshops, usually overused. Semantic colour only.
8. **Genres.** muelle is a data collection dashboard for an expert, frequent user: "Repository" for the global
   view (tabs or overflow, numbers, plenty of meta information, links to explore) and a little "Analytic" for
   the per-site page. Curated genres (magazine, infographic, mini) are ruled out.
9. **Guidelines that apply:** choose KPIs carefully, group by attribute, order by time, show information rather
   than data, state your metadata, use colour carefully, minimise interaction ("if no interaction solves it,
   do that"), express relations between widgets through layout.
10. **Gaps.** It says nothing about actions, forms, confirmations or logs; those come from sr.ht and Axiom.

**Decisions it forces on muelle (to take during the rounds)**

| Id | Decision | Round |
|----|----------|-------|
| T1 | One health indicator per site, or one column per facet (deploy, backup, updates, checks)? | 2 |
| T2 | Site page: one long page, or tabs? | 4 |
| T3 | How details open: plain links, `<details>`, or tooltips? | 4-5 |
| T4 | Extra encodings (small trend charts) or numbers and words only? | 2 |
| T5 | Where "checked N min ago" goes: per widget, per row, or once in the header? | 2 |
| T6 | How much colour, and exactly where? | 3 |
| T7 | What mobile drops or simplifies | 7 |
| T8 | Plain links and forms only, or htmx for live logs and auto-refresh? (touches #56) | 5 |
| T9 | Where jobs, alerts and the audit log live | 2-4 |

**Method.** The authors' workshop has six timed worksheets: context and genre, structure, data and representation,
layout, screenspace and interaction, final mockup "in two versions if undecided"; the pattern list is then used as
a checklist. `PLAN.md` adapts this: one round per step, 2-3 options, same data, a written decision each time.
