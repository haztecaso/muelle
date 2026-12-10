# Web UI visual choice flow (issue #55)

Temporary: `design/` is deleted once the web UI is implemented.

## Why a flow

A first attempt generated ten "visual worlds" in parallel from one shared layout. They all looked the same and
obviously machine-made: the structure never varied, only the skin. This flow fixes that:

- The maintainer chooses along **independent axes** (register, density, structure, status language, ...), not
  between finished looks.
- Each round varies **one thing** and shows **real, anonymised data** (same data in every option).
- Options are written by hand from **real references**, never from invented metaphors.
- Every decision is recorded with its reason, so the final design system is the sum of choices.

## Starting point (from the research)

What the maintainer likes and dislikes: `REFERENCES.md` (round 0 result). Reports: `research/*.md`.
Screenshots are local only (`research/shots/`).

Constraints that hold for every option (they come from the references the maintainer likes, and from the stack):

1. Server-rendered HTML, a few KB of hand-written CSS, no framework, no web fonts, no icon font. JS only as
   progressive enhancement (keyboard map, live log).
2. No cards, no shadows, no gradients, no rounded pills. Hairlines and whitespace do the grouping.
3. Colour only means state. Status is always **icon + word**, never colour alone.
4. Relative times in the text (`3 hours ago`), the exact time in `title`. Every cached snapshot shows its age.
5. No modals. Details and confirmations are pages. Destructive actions: a page that states the consequence,
   then a second confirmation (type the site name), then POST.
6. CSS custom properties named by role (as in Miniflux), light plus `prefers-color-scheme` dark.
7. Environment (prod / next / preview / staging) is visible wherever an action or URL appears.

These constrain #56 (stack) but do not decide it.

## The decision axes

| # | Axis | Options come from | Decided in |
|---|------|-------------------|-----------|
| A1 | Register: how much box, border and underline, inside the sr.ht family | sr.ht (grey panels, 1px borders, square buttons, underlined links) | Round 1 |
| A2 | Type: monospace as a first-class option (all-mono / sans UI with mono data / sans with mono only for logs and hashes), size, line height | sr.ht, Axiom | Round 1 |
| A3 | Palette: white vs grey panel ground; one link colour; status colours only | sr.ht, Plausible (greys) | Round 1 |
| A4 | Dashboard structure and page grid | sr.ht event boxes and column layouts, sr.ht tracker table, Plausible grid and wrapping | Round 2 |
| A5 | Where "needs attention" lives | top list, inline marks only, both | Round 2 |
| A6 | Status language | word + icon (sr.ht), left edge bar (Axiom) | Round 3 |
| A7 | Environment marking | plain label, outlined label, left rule colour, top banner | Round 3 |
| A8 | Navigation (top bar and in-page tabs, with a designed mobile version) | HN plain text top bar, sr.ht tab strip and breadcrumb bar | Round 4 |
| A9 | Site page structure | tabs, one long page, sidebar `dl` + main column | Round 4 |
| A10 | Job page and logs | sr.ht job page layout + Axiom-style log table (monospace, bold keys, edge bars) | Round 5 |
| A11 | Destructive flow | sr.ht confirm page, plus typing the site name and restating the target | Round 6 |
| A12 | Metrics widgets (cache, disk) | Plausible widget layout (stats row, label + number rows, tabs in the header) drawn square and untinted, plain table, numbers only | Round 6 |
| A13 | Mobile | sr.ht tab strip on mobile, Plausible wrapping, drop columns | Round 7 |

Open decisions of #55 resolved here: where the output lives (`design/`, temporary) and desktop-first vs mobile
(A13, decided last, with everything else already fixed).

## How a round works

1. I build 2-3 options for the round's axes from one shared kit (`design/kit/tokens.css` + `base.css`) with the
   same data (`design/data.md`, the shape and proportions of a real host, names `*.test`).
2. Options live on one gallery page per round (`design/rounds/NN-name/index.html`), side by side, with a switch
   (radio buttons toggling `data-*` attributes, vanilla JS) so you can flip one axis and keep the others.
3. I take screenshots (desktop 1440 and mobile 390), look at them, and fix overflow before showing anything.
4. You answer per axis: a letter, `mix: X from A + Y from B`, or free notes ("too grey", "meta too small").
   "None of these" is always valid and sends me back to the references.
5. I write the decision in `design/DECISIONS.md` as `A4: two-line list because ...`, update the kit, and
   move to the next round on top of what is already decided.

Rules for me: one author, no parallel generation of whole screens; options differ in structure, not only colour;
at most three options per axis; nothing decorative that is not in a reference you chose.

## Rounds

| Round | Screen used | Axes | Output |
|-------|-------------|------|--------|
| 0 | none | Done: the maintainer reviewed the research and chose what to take and what to ignore | `design/REFERENCES.md` |
| 1 | jobs list (the simplest screen all references share) | A1, A2, A3 | `tokens.css`, base type and palette |
| 2 | global dashboard | A4, A5 | dashboard layout |
| 3 | dashboard + one site row | A6, A7 | status and environment vocabulary |
| 4 | per-site page (static, then WordPress) | A8, A9 | navigation and site page |
| 5 | job page with log | A10 | job and log view |
| 6 | restore flow, metrics block | A11, A12 | destructive flow, panels |
| 7 | all screens at 390px | A13 | responsive rules |
| 8 | full set + empty, error and loading states | none | consistency pass, `design/README.md` (short design system), input for #56 |

Screens beyond these (backups, checks, alerts, audit log, previews) reuse the kit and are built in round 8 only
to confirm it holds.

## Definition of done for #55

- Decisions A1-A13 recorded in `DECISIONS.md`, each with a reason and the reference it came from.
- A static prototype of every screen in the inventory, in the chosen style, with realistic data and states.
- A short design system (tokens, components, patterns) as input to #56.
- `design/` deleted by the PR that implements the UI.
