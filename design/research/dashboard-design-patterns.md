# Dashboard Design Patterns (Bach et al.) applied to muelle

Source: <https://dashboarddesignpatterns.github.io/> and the paper
Bach, Freeman, Abdul-Rahman, Turkay, Khan, Fan, Chen, *Dashboard Design
Patterns*, IEEE VIS 2022 / TVCG 2023 (arXiv 2205.00757). Also read: the
workshop slides, the six worksheets and the 8-page cheatsheet PDF linked from
`workshopoutline`.

## Summary

- An academic catalogue: 42 patterns in **8 groups**, coded from 144 real
  dashboards, plus 6 "genres" (common pattern combinations), a 4-parameter
  tradeoff model, 20 high-level guidelines and a 7-stage design process.
- Its value for muelle is the **vocabulary and the process**, not the visual
  style: it gives names for each decision so the maintainer can choose "2-3
  good candidates" per step instead of reacting to whole mockups.
- muelle is a **data collection** dashboard for an **expert, frequent** user,
  closest to the paper's *Repository* genre for the global view and
  *Analytic*-light for the per-site page; it should reject the curated/
  infographic genres outright.
- Recommended core: Thresholds + Single values, Tables with Indicators,
  Stratified + Table layouts, Hierarchical structure, Overflow, Navigation and
  Filter & Focus only, Semantic colour only, Update information everywhere.
- The workshop's worksheet sequence (context, structure, data/representation,
  layout, screenspace/interaction, final mockup in two versions) maps directly
  onto a step-by-step choice process with the maintainer (see last section).

## Pages visited and screenshots

| URL | Screenshot |
|---|---|
| `/` (home) | `shots/ddp/home-desktop.png`, `shots/ddp/home-mobile.png` |
| `/patterns.html` | `shots/ddp/patterns-desktop.png`, `shots/ddp/patterns-full.png`, `shots/ddp/patterns-mobile.png` |
| `/types.html` (Dashboard Genres) | `shots/ddp/types-desktop.png` |
| `/tradeoffs.html` | `shots/ddp/tradeoffs-full.png` |
| `/processguidelines.html` | `shots/ddp/process-full.png` |
| `/workshop.html`, `/workshopoutline` | `shots/ddp/workshopoutline-desktop.png` |
| `/paper.html` -> arXiv PDF, workshop slides, worksheets, cheatsheets PDFs | (text extracted, not screenshotted) |

The site itself is a stock Jekyll "minimal" theme by orderedlist: fixed left
column with logo and nav, a ~500px text column, Noto Sans, links `#267CB9`,
headings `#222`/`#393939`, 7.5 KB of CSS, no framework, no meaningful JS. It
is a document, not a product; nothing to borrow visually except that the
two-column docs layout reads well. The useful visual asset is the
**cheatsheet** (one image with all 8 groups as icon rows, several drawn on a
"more data/detail <-> less data/detail" axis).

## The catalogue (all groups, condensed)

Percentages are how often the pattern occurred in the 144 coded dashboards.

**Content**

1. *Data information* (abstraction level, more data -> less data):
   Detailed dataset (94%), Aggregated (67%), Filtered (42%), Thresholds (21%,
   an explicit good/bad/neutral judgment, "one of the highest levels of
   abstraction"), Derived values (69%, e.g. trends, KPIs), Single/Individual
   value (88%, e.g. latest value).
2. *Meta information*: Data source, Disclaimer, Data description, Update
   information (64-73%, timestamps), Annotations (10%).
3. *Visual representation* (more detail -> less detail): Table (42%), List
   (text lists, tickers), Detailed visualization (88%), Miniature/Signature
   chart (21%, sparkline-like, no axes), Progress bars & gauges (17%),
   Indicators (cheatsheet only: traffic-light dots), Pictograms (as data or as
   index), Trend arrows (13%), Numbers (62%).

**Composition**

4. *Page layout*: Open (22%), Table (19%, rows/columns with repeated
   encoding, "imply direct comparison"), Stratified (49%, top-down
   importance), Grouped (33%, explicit visual groups), Schematic (1%, layout
   mirrors an external structure such as a workflow). Combinations are normal.
5. *Screenspace* (more concise -> less concise): Screenfit (44%), Overflow
   (22%, scroll), Detail-on-demand (47%, tooltips/popups), Parameterization
   (52%, filters/selectors), Multiple pages (42%).
6. *Structure* (across pages): Single page (61%), Parallel (16%, same layout
   repeated per facet), Hierarchical (19%, drill-down), Open (8%), Semantic
   (pages follow domain semantics; on the site, not in the paper counts).
7. *Interaction*: Exploration (89%; brushing+linking, details), Navigation
   (76%; tabs, links, buttons, scroll; constrained or unconstrained), Filter &
   Focus / drill-down (55%; search, checkboxes), Personalization (23%; add,
   resize, reorder widgets).
8. *Color*: Distinct, Shared (35%), Data encoding (80%), Semantic (26%,
   traffic light), Emotive (6%). Workshop advice: colour was usually
   overused; remove it where not necessary.

**Genres**: curated (Static, Magazine, Infographic, Embedded mini) vs data
collection (Analytic, Repository). Repository = overflow + tabs, numbers and
common charts, extensive meta information (source, description, update
info), navigation and links to explore/filter/download. Analytic = full
charts, tabs/linked pages, exploration; explicitly *no overflow* because
scrolling hampers comparison.

**Tradeoff model** (`tradeoffs.html`, paper Fig. 6): four parameters you want
to minimise: **screenspace, number of pages, abstraction, interactivity**.
Minimising one forces an increase in one or more of the others ("stress").
The process page adds a wider, informal web of factors: User, Workspace,
Information, KPIs, Layout, Interaction, Data, Visual design, Screen space.

**Guidelines worth keeping for muelle** (from the 20 + 8): don't overwhelm;
carefully choose KPIs; align with existing workflows; provide consistency;
manage complexity; group by attribute; order by time; show information rather
than data; state your meta data; use colour carefully; provide redundant
views where space allows (number + trend + signature chart); avoid overflow
where comparison matters; minimise interaction ("if you can solve it with no
interaction, go for it"); choose a layout that expresses relations between
widgets.

**Workshop findings relevant here**: expert/frequent users want more data and
"self-serving" dashboards (analytic/repository), less narrative; single
values without context (past value, trend, threshold) confuse; colour
consistency was the most common problem; participants used the patterns
first to generate options and then as a **checklist** to review decisions;
the vocabulary narrowed "endless options to 2-3 good candidates" and produced
"a written plan" ("we build an X dashboard; because of Y, paginated, with
interaction Z").

## Applying it to muelle

### Stage 0 context (as the workshop would phrase it)

- Audience: one technical operator, the author of the NixOS configuration;
  data literate, knows every site. Expert + frequent: needs little guidance,
  wants dense, exact data.
- Setting: desktop browser most of the time, occasionally a phone when an
  alert arrives; checks are short and frequent; no wall display.
- Tasks: (a) "is anything wrong?" at a glance, (b) find which site and why,
  (c) act: promote next to prod, roll back, restore a backup, run an update,
  read a job log, (d) audit afterwards.
- Genre: global dashboard = **Repository** dashboard with a curated top strip
  (a small **Static** element); per-site page = **Repository** page with
  **Analytic**-style detail only where it pays (cache metrics, job logs).
  Not Magazine, not Infographic, not Embedded mini.

### Global dashboard (~10 sites)

| Group | Recommended pattern(s) | Why |
|---|---|---|
| Data information | **Thresholds**, **Single value**, **Derived values**; **Aggregated** only for the top strip | The question is "good/bad/needs attention", which is literally a threshold. Per site: latest release, last backup age, pending updates count, last check result are single values; "backup age" and "days since deploy" are derived. Aggregation ("2 sites need attention, 1 job running") only as the top line. |
| Meta information | **Update information** (mandatory), **Data source** (lightly) | Each status must say when it was observed ("checked 4 min ago"), otherwise a green dot is a lie. Data source = which check/timer produced it, shown on hover or as a link to the job. Skip Disclaimers, Descriptions, Annotations. |
| Visual representation | **Table** with **Indicators** and **Numbers**; optional **Miniature chart** column | ~10 sites x a fixed set of facets is the textbook Table case. Indicators (a status glyph/dot per cell) carry the thresholds; text numbers for counts and ages. A signature chart (e.g. cache hit or response trend) is optional and the first thing to cut. No gauges, no pictograms, no trend arrows on the home page. |
| Page layout | **Stratified** (attention strip on top, then the site table, then recent jobs/alerts) + **Table** layout for the sites | Stratified puts "what needs me" first; the table layout makes sites directly comparable and repeats the same encoding per row, which the paper says aids retrieval. |
| Screenspace | **Screenfit** on desktop for the strip + table; **Overflow** below for recent activity; **Detail-on-demand** only via `title`/links | 10 rows fit easily on 1440x900, so the main comparison should not scroll. Activity lists can overflow since they are read, not compared. Avoid JS tooltips; a link to the site page is the detail. |
| Structure | **Hierarchical** (dashboard -> site -> release/job/backup) | Drill-down from overview to detail is exactly the hierarchical pattern; jobs, alerts and audit log are parallel siblings at the top level. |
| Interaction | **Navigation** (links, unconstrained) and minimal **Filter & Focus** (e.g. "only problems", kind=static/wordpress) | Guideline: minimise interaction. No Exploration (brushing/linking), no Personalization (drag/reorder/resize widgets); one operator, the configuration already defines what matters. |
| Color | **Semantic** only (ok / warning / failing / unknown), everything else neutral | Matches the maintainer's sr.ht/HN taste and the workshop advice to remove colour where unnecessary. Never use colour for site kind or slot; use text. Pair colour with a glyph or word for accessibility. |

### Per-site page

| Group | Recommended pattern(s) | Why |
|---|---|---|
| Data information | Header: **Single values** + **Thresholds** (state of prod, next, backup age, updates). Sections: **Filtered** detailed datasets (last N releases, last N backups, last N jobs) | The paper's "filtered" pattern is the "last 14 days" idea: show recent rows, link to the full list. |
| Meta information | **Update information** per section; **Data source** as links to the job/log that produced each fact; **Annotations** on the release list (who promoted, which job) | Audit needs provenance; annotations here are textual, not graphical. |
| Visual representation | **Tables** for slots, releases, backups, inventory, updates; **Lists** for alerts/audit entries; **Detailed visualization** only for cache metrics (one small chart with axes) and a monospace log view for jobs; **Numbers** for disk/cache sizes | "Simpler is better: bar charts, line charts and tables" (workshop quote). Cache metrics are the only real time series; everything else is records. |
| Page layout | **Stratified** (identity + state on top, actions next, history below) combined with **Grouped** (one titled section per facet: Slots, Releases, Backups, Inventory, Updates, Checks, Cache) | Grouping by attribute is a guideline; sections with plain headings and rules, sr.ht style, not cards. Slots prod/next/previews could use a small **Table** layout (one row per slot, same columns) so they are comparable. |
| Screenspace | Choice between **Overflow** (one long page) and **Multiple pages** (tabs per facet); detail-on-demand for job logs (link to job page, not modal) | See tradeoff T2. |
| Structure | **Hierarchical** under the site; sub-pages (if any) are **Parallel** facets | Every site page repeats the same layout (parallel across sites), so learning one teaches all. |
| Interaction | **Navigation**; **Filter & Focus** only on long lists (releases, audit); destructive actions as plain forms with the double confirmation | Action buttons are not a dashboard pattern in the catalogue; the paper does not cover write operations. Keep them visibly separate from read-only data (own group). |
| Color | **Semantic** only, identical mapping to the global dashboard (Shared scheme in the paper's sense for the state colours) | Colour consistency was the top issue in the workshop. Red is reserved for failing state and destructive buttons. |

### Tradeoffs muelle must decide

Framed with the paper's four parameters (screenspace, pages, abstraction,
interactivity); each item is a choice for the maintainer.

1. **T1 - Abstraction on the home table.** One indicator per site
   (aggregated "health", most abstract, screenfit even on mobile) vs one
   column per facet (prod, next, backup, updates, checks: less abstract,
   wider, needs horizontal space or drops columns on mobile).
2. **T2 - Pages vs overflow on the site page.** One long overflowing page
   (zero clicks, ctrl-F works, sr.ht-like) vs tabs per facet (screenfit per
   tab, more navigation, URLs per facet). Hybrid: overflow page with recent
   items and "all releases / all backups" sub-pages.
3. **T3 - Detail-on-demand mechanism.** Plain links to new pages (no JS) vs
   `<details>` disclosure (no JS, keeps context) vs tooltips/popovers (needs
   JS or `title`, weak on mobile). Affects how much the table cells can say.
4. **T4 - Redundant encodings.** Whether to add signature charts or trend
   arrows next to numbers (the guideline recommends redundancy where space
   allows; the maintainer's minimalist taste argues against). Candidate:
   only cache metrics get a miniature chart.
5. **T5 - Where meta information lives.** Inline "checked 4 min ago" in every
   cell (honest, noisy) vs one timestamp per section/table vs only on hover.
6. **T6 - Colour budget.** Semantic colour on the dot/glyph only vs on the
   whole row/cell background vs text colour. Also: is "unknown/stale" a
   colour or a grey?
7. **T7 - Mobile.** Paper: responsive dashboards change abstraction, not just
   layout. Decide whether mobile shows the same table (overflow-x scroll), a
   reduced table (higher abstraction: one health column), or a list.
8. **T8 - Interaction ceiling.** Server-rendered with links and forms only,
   vs htmx for live job logs and auto-refresh. Auto-refresh is a hidden form
   of "update information"; live logs reduce pages but add interactivity.
9. **T9 - Global activity placement.** Jobs, alerts and audit as their own
   top-level pages (more pages, cleaner home) vs a short stratified block on
   the home page (overflow, more at a glance).

## Method for the step-by-step visual choice process

What the authors actually used (workshop, 2 weeks, 23 participants): a kickoff
that shows real examples and asks "what do you see / like / dislike", the
tradeoff model, then one **worksheet per pattern group**, each 10-15 minutes,
each asking a narrow question and ending with a choice; patterns as a
**checklist** to review the result; final mockup "in two versions if you
cannot decide". There are no physical design cards in their method (they cite
card toolkits such as VizItCards but use a printed cheatsheet + worksheets).
The cheatsheet works as a card deck though: each pattern has a name and an
icon, so it can be pointed at.

Proposed adaptation for muelle (one round per step, maintainer picks, the
choice is written down as one sentence):

0. **Context sheet** (once): confirm the Stage 0 answers above, pick the genre
   ("Repository dashboard for an expert, frequent user"). Output: one
   paragraph.
1. **Structure** (Worksheet 2): show the page tree as two or three small
   sketches (hierarchical only; hierarchical + parallel tabs; flat with
   anchors). Decide T2 and T9. Output: the list of pages and their URLs.
2. **Data & representation** (Worksheet 3), per page: for each facet (prod,
   next, backups, updates, checks, cache), choose an abstraction level from
   the cheatsheet row (detailed -> single value) and a representation
   (table cell text / indicator / number / miniature chart). Present as a
   matrix facet x option, maintainer ticks one per row. Decides T1, T4, T5.
3. **Layout** (Worksheet 4): render the same content in 2-3 layouts
   (stratified+table, stratified+grouped, open) as static HTML wireframes with
   identical data; pick one per page.
4. **Screenspace & interaction** (Worksheet 5): show the chosen layout at
   1440x900 and 390x844; decide T3, T7, T8 by looking at what overflows.
5. **Color** (the paper's 5th stage in the workshop): one palette sheet with
   the four semantic states applied three ways (dot only, text colour, cell
   tint); decide T6.
6. **Final mockup** (Worksheet 6): one HTML mockup per page, or two where a
   decision is still open, then run the pattern list as a **checklist**
   review: every element on screen should name its pattern; anything that
   cannot is a candidate to remove ("avoid visual clutter").

Practical notes: keep the alternatives side by side with the same fake data
(`*.test` sites) so only the pattern differs; record each decision as "We use
X because Y" in the design doc, which is exactly the "written plan" the
participants valued; revisit a previous step if a later one creates stress
(the tradeoff model expects iteration).

## What to take and what to avoid

Take: the vocabulary (name every element by its pattern), the four-parameter
tradeoff framing for discussions, the worksheet sequence as the agenda for
design sessions, the checklist review at the end, Thresholds + Update
information as the core of an ops dashboard, Table layout for comparable
sites.

Avoid: the corpus is mostly public COVID/business dashboards for broad
audiences; patterns like Gauges, Pictograms, Emotive colour, Personalization,
Open layouts with tiles, and the Magazine/Infographic genres are what make
admin UIs look like generic SaaS and should be explicitly ruled out. The
catalogue also has no patterns for actions, forms, confirmations or logs; those
need other references (sr.ht, the consoles research).
