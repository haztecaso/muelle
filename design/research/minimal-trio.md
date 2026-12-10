# Minimal trio: Miniflux, Pinboard, Hacker News

Research for the muelle web UI (#55). Visited 2026-12-10.

## Summary

- All three are **text-first, server-rendered, link-coloured** UIs. They have almost no chrome: one
  thin header line (a dotted rule on Pinboard and Miniflux, an orange bar on HN), then content on the page
  background, with no cards, shadows, sidebars or icon toolbars.
- The density comes from **two type sizes per row**: a primary line (title, about 13px) and a smaller grey
  metadata line (7-9pt on HN, 0.8em on Miniflux, 90% #777 on Pinboard). The metadata reads as one
  sentence: "2156 points by x 5 hours ago | 499 comments".
- The calm comes from a **restricted palette**: black or dark-grey text, one link colour, one muted grey
  for everything secondary, and at most one accent (HN orange #ff6600, Pinboard tag brown #a51, Miniflux
  yellow category pill). Colour marks state, never decoration.
- Everything uses the **system or default fonts** (Verdana on HN, Helvetica on Pinboard, a `system-ui`
  stack on Miniflux). There are no web fonts, no icon fonts (Miniflux uses inline SVG sprites) and very
  little JS (HN 5 KB, Pinboard 50 KB, Miniflux 45 KB, and every page works without it).
- Miniflux is the closest model for muelle: an operator tool with CSS-variable themes (light, dark,
  system), dotted-border items, inline "Are you sure? yes / no" confirmations, a full keyboard map, and
  25 KB of hand-written CSS.

## Pages visited and screenshots

All paths are relative to `design/research/shots/minimal/`.

| Site | URL | Screenshot |
|---|---|---|
| Miniflux | https://miniflux.app/ | `miniflux-home.png`, `miniflux-home-mobile.png` |
| Miniflux | https://miniflux.app/features.html | `miniflux-features.png` |
| Miniflux | https://miniflux.app/docs/ | `miniflux-docs.png` |
| Miniflux | https://miniflux.app/screenshots.html | `miniflux-screenshots.png` |
| Miniflux product (official images) | /images/overview-dark.png, feeds(-dark).png, entry_view.png, keyboard-navigation.png, mobile-view.png | `miniflux-product-*.png` |
| Pinboard | https://pinboard.in/ (landing + login buttons) | `pinboard-home.png` |
| Pinboard | https://pinboard.in/popular/ | `pinboard-popular.png`, `pinboard-popular-mobile.png` |
| Pinboard | https://pinboard.in/recent/ | `pinboard-recent.png` |
| Pinboard | https://pinboard.in/t:nixos/ (a captcha wall, a useful "interstitial/error" state) | `pinboard-tag.png` |
| Pinboard | https://pinboard.in/tour/, /about/ | `pinboard-tour.png`, `pinboard-about.png` |
| Pinboard | https://pinboard.in/login/ | `pinboard-login.png` |
| Pinboard product (tour images) | bookmark, private, unread examples | `pinboard-product-*.png` |
| HN | https://news.ycombinator.com/ | `hn-front.png`, `hn-front-mobile.png` |
| HN | /newest, /show | `hn-newest.png`, `hn-show.png` |
| HN | /item?id=50840177 (comment thread) | `hn-item.png` |
| HN | /user?id=pg | `hn-user.png` |
| HN | /login (unstyled bare HTML) | `hn-login.png` |

## Stack and code findings

### Miniflux (the Go app, `miniflux/v2/internal/ui/static/css`)

- **No framework.** Hand-written CSS: `common.css` 25,106 B (about 1,190 lines). One theme file per
  scheme: `light.css` 3,613 B, `dark.css` 3,695 B, `system.css` 7,579 B (light variables plus an
  `@media (prefers-color-scheme: dark)` block). Font files: `sans_serif.css` 328 B, `serif.css` 195 B.
  Total CSS is about 40 KB, unminified in the repo and bundled by the server.
- **Theming through about 89 CSS custom properties** named by role, not by colour: `--link-color`,
  `--item-meta-li-color`, `--current-item-border-color`, `--feed-has-unread-background-color` and so on.
  Every theme file is only a `:root {}` block. This is the cleanest pattern of the three.
- **Font:** a `system-ui, -apple-system, "Segoe UI", Roboto, …, "Noto Sans", sans-serif` stack. The
  entry body can switch to serif (a user setting). Sizes are relative: page h1 `1.5rem` weight 500 with a
  `1px dotted` bottom border, item title `1rem` weight 600, `.item-meta` `0.8em`, `.item-meta-info`
  `0.85em` of that, icon-link row `0.8rem`.
- **Palette (light):** text #333, links #3366CC, link hover #333, visited purple, focus red, meta
  #777/#aaa, borders #ddd, category pill bg #fffcd7 with border #d5d458, "has unread" feed bg #dfd with
  border #bee6bc, current item border 3px #bce. Alerts reuse Bootstrap 2 colours (#fcf8e3/#c09853,
  #dff0d8/#468847, #f2dede/#b94a48). Danger button #d14836. **Dark:** bg #222, text #efefef, links #aaa,
  borders #666.
- **Borders and radius:** item `border: 1px dotted var(--item-border-color)` with `padding: 5px` and
  `margin-bottom: 20px`. Buttons have `border-radius: unset`, padding `3px 10px`. Radius 5px appears only
  on pills and toasts.
- **Separators:** meta items use `li:not(:last-child):after { content: "|"; color: #aaa }`, so the
  pipes are CSS, not markup.
- **Tables:** `border-collapse`, `1px solid #ddd` on every cell, `padding: 5px`, header bg #fcfcfc
  weight 400, row hover #f9f9f9. Plain.
- **Layout:** `body { max-width: 900px; margin: auto }` from 620px up. Below that the nav collapses
  behind the logo (a `<details>`-like toggle). There is no grid system.
- **JS:** `app.js` 45 KB, vanilla, progressive. It handles keyboard shortcuts, inline confirmations,
  touch gestures and WebAuthn.
- **Keyboard map** (from `app.js`): `g u` unread, `g b` starred, `g h` history, `g f` feeds, `g c`
  categories, `g s` settings, `j/k` or `n/p` next/previous item, `h/l` previous/next page, `o` open, `v`
  original, `m` toggle read, `s` star, `A` mark page read, `R` refresh, `/` search, `?` help overlay,
  `#` and `+` add.
- **Confirmation:** `data-confirm` on a link or button replaces it inline with "Are you sure? **yes** /
  no" in red (`.confirm { color: #ed2d04; font-weight: 500 }`). There is no modal.

### Pinboard

- **No framework**, CSS from about 2009. Nine small stylesheets, **20,476 B in total** (`new_main.css`
  6.3 KB, the rest 1-2.5 KB each). The responsive split is done at load time with
  `<link media="(min-width:640px)" href="skeleton.css">` against `phone_skeleton.css` and
  `mobile_bookmarks.css`.
- **Font:** `body { font-size: 13px; font-family: helvetica, sans-serif }`. Sizes are percentages:
  `.bookmark_title 110%`, `.when 90% #777`, `.url_link 90% #888`, `h1 1.8em normal`. The landing quotes
  use Times as the only flourish.
- **Palette:** text #333, links #11a (visited #51a), **tags #a51 (brown-orange)**, unread title #a41,
  description #555, "faint" #aaa, edit/delete links **#aaa** (visited #ccc), private bookmark bg #f2f2f2
  with border #ddd, `.confirm { color: red }`, logo #6495ed. The most frequent colours across all CSS are
  #aaa (39), #888 (16) and #555 (11), so it is overwhelmingly greys.
- **Layout:** float-based. `#content { width: 1050px }`, main column `max-width: 700px`, right bar 320px
  (search plus tag cloud). The header is a logo left, links right separated by ` · `, then a
  `1px dotted` rule.
- **Bookmark item** markup: title link, `<br>`, tag links, `<br>`, relative time link
  (`title="2026.12.10 17:22:08"` holds the absolute time), "by user", and faint action links. Separation
  comes from vertical whitespace only (`margin-bottom: 1.3em`), with no borders.
- **JS:** `omnibus.js` 30 KB and `pin.js` 20 KB. They power inline edit and star, and listing works
  without them. Light only (`color-scheme: light`, though `Canvas`/`CanvasText` are set).
- **Forms:** the login form is native inputs with `label:` text inline and a default grey `Submit`
  button. The only styled buttons are the two pill buttons on the landing page.

### Hacker News

- **No framework, table layout.** `news.css` 7,456 B. `hn.js` 5,358 B (votes, collapse). The front page
  HTML is 32.7 KB. The page is `<table id="hnmain" width="85%" bgcolor="#f6f6ef">`, the header a nested
  table with `bgcolor="#ff6600"`, and each story is two `<tr>` rows (`athing` and a subtext row) plus a
  5px spacer row.
- **Font:** `Verdana, Geneva, sans-serif` everywhere. Sizes in **pt**: body and title `10pt`, comment
  `9pt`, comment header `8pt`, `.subtext 7pt`, footer links `8pt`. Inputs and textarea use `monospace
  10pt`. Mobile (300-750px) bumps `.title` and `.comment` to `inherit` and the subtext to about 12px.
- **Palette:** #000 for titles, **#828282 for everything else** (14 occurrences), page bg #f6f6ef, header
  #ff6600, the current nav item white (`.topsel`). Downvoted comments fade through a 10-step grey ramp
  `.c00 .c5a .c73 .c82 .c88 .c9c .cae .cbe .cce .cdd` (#000 to #ddd). **Visited links turn grey**, so read
  state comes from the browser for free.
- **Links:** `text-decoration: none` except inside comments, where they are underlined. Meta links get
  an underline only on hover.
- **Metadata:** `<span class="age" title="2026-12-10T12:11:35"><a>5 hours ago</a></span>` gives relative
  text with the absolute time in a tooltip. The domain shows in parentheses after the title as
  `(github.com/qwenlm)` in `.sitestr` grey 8pt. Counts are plain words: "2156 points", "499 comments",
  "discuss" when there are none.
- **Responsive:** one media query block, with stepped `.comment max-width` breakpoints every about 90px.
  No dark mode. `/login` is completely unstyled browser-default HTML.

### Numbers side by side

| | Miniflux | Pinboard | HN |
|---|---|---|---|
| CSS bytes | about 40 KB (25 KB core) | 20.5 KB (9 files) | 7.5 KB |
| JS bytes | 45 KB | 50 KB | 5.4 KB |
| Base font | system-ui stack, 16px | Helvetica 13px | Verdana 10pt (about 13.3px) |
| Meta size | 0.8em → about 12.8px, then 0.85em | 90% → about 11.7px | 7pt → about 9.3px |
| Link colour | #3366CC | #11a | #000 (titles), #828282 (meta) |
| Secondary grey | #777 / #aaa | #888 / #aaa | #828282 |
| Accent | yellow pill #fffcd7 | tag brown #a51 | orange #ff6600 |
| Separators | dotted 1px #ddd, CSS `\|` | dotted rule, ` · ` text | `\|` text |
| Radius | none (pills 5px) | none | none |
| Dark mode | yes (light/dark/system vars) | no | no |
| Layout | flex, max-width 900px | floats, 1050px fixed | tables, 85% width |

## Layouts and components inventory

- **Navigation:** always a single horizontal text row, with no icons on Pinboard or HN and small
  line-icons on Miniflux. The current section is marked by weight (Miniflux 600), colour (HN white on
  orange) or a yellow highlight (Pinboard language list). Mobile: HN wraps, Pinboard shrinks, Miniflux
  collapses behind the logo.
- **Page header:** Miniflux has an `h1` with a count in parentheses, "Unread (24)" or "Feeds (7)", over
  a dotted underline, followed directly by a row of text-link actions ("+ Add feed · Export · Import ·
  Refresh all feeds in the background"). This header pattern fits muelle well.
- **Lists:** HN is a numbered two-line row (title + domain / grey meta). Pinboard is a three-line block
  (title / tags / when-by-actions). Miniflux is a dotted-border box with a title line, a meta line and an
  action line. None uses a "card" with shadow.
- **Status markers:** colour of the title or background only. Miniflux has a green bg #dfd for feeds with
  unread items and a yellow bg #fcf8e3 for feeds with parse errors (the error text inside). Pinboard
  shows an unread title in red-brown and a private item as a grey box. HN fades greys for downvotes and
  has `[dead]` and `[flagged]` text tags.
- **Badges:** only Miniflux's category pill (yellow bg, thin olive border, 5px radius). Counts are
  inline text "(5 / 5)" or "499 comments", never bubbles. Pinboard's popular count is a tiny grey number
  after the title (`LLM UI Smells 18`).
- **Actions:** text links in grey (#777 Miniflux, #aaa Pinboard, #828282 HN). Destructive ones are not
  red, just faint, and turn into a red inline confirmation when clicked (Miniflux `.confirm`, Pinboard
  `.confirm { color: red }`).
- **Forms:** native controls. Miniflux has a focused input glow `0 0 8px rgba(82,168,236,.6)`, square
  buttons, primary #4d90fe and danger #d14836. The login page is a centred 300px column. HN and Pinboard
  use default browser controls.
- **Pagination:** Miniflux "« First ‹ Previous ... Next › Last »" in grey (#ddd when disabled). HN has a
  single "More" link. Pinboard has "« earlier".
- **Flash and alerts:** Miniflux uses Bootstrap-2-style alert boxes (yellow, green, red, blue) plus a
  CSS-animated toast. HN and Pinboard put plain inline text at the top (HN's Show page has a grey
  instruction line, Pinboard's captcha page plain paragraphs).
- **Empty and error states:** plain sentences (Pinboard captcha wall: two lines of text and a blue
  square). Miniflux shows "There is no article in this section." in an info alert.
- **Logs and code:** HN `pre` uses `white-space: pre-wrap; overflow-wrap: anywhere`. Miniflux entry code
  is bg #f0f0f0 with border #ddd. None has a log viewer.
- **Key/value detail:** HN `/user` is a 2-column table, with grey labels ("created:", "karma:") and black
  values, no borders and tight rows. It is the most compact detail view possible.

## What muelle could take

Each item is mapped to a muelle screen.

1. **Dashboard (about 10 sites) as an HN-style two-line list or a plain table.** Line 1: site name (link,
   dark) and domain in grey parentheses `(example.test)`. Line 2 in small grey: `static · prod 3f2a1c ·
   deployed 2 hours ago · next 1 preview · backup 6 hours ago · 0 alerts`. With 10 sites everything fits
   in one viewport at a 13px base and an 11px meta line. Number or order rows by attention needed, as HN
   orders by rank.
2. **Relative times with absolute tooltips** everywhere (HN `span.age[title=ISO]`, Pinboard `.when`):
   "5 hours ago" with `title="2026-12-10T12:11:35Z"`. Wrap it in `<time datetime>` for accessibility.
3. **One accent colour, used only for state.** Text #222/#333, a single link blue, a single grey (#777
   to #828282) for meta and actions, plus red and amber for failing and warning states only, the way
   Miniflux tints only feeds with errors (#fcf8e3) or unread items (#dfd). In muelle: tint a site row
   amber when a check warns, red when a job failed or a backup is stale, and leave it untinted otherwise.
4. **Theme by role-named CSS variables, with light, dark and system** exactly as Miniflux does: one
   `common.css` plus tiny `:root{}` theme files and a `prefers-color-scheme` block. It needs no JS and
   suits a stdlib Python server that serves static CSS.
5. **Page header pattern** from Miniflux for every site page: `h1 "site.test"` with a dotted underline,
   then a row of text actions ("Deploy next → prod · Run backup · Run checks · Open"). Counts go in
   parentheses in headings: "Releases (12)", "Alerts (2)", "Jobs (3 running)".
6. **Meta separators in CSS** (`li:not(:last-child)::after { content: "·" }`), so templates stay clean
   lists.
7. **Destructive actions: faint text link, then an inline red "Are you sure? yes / no"** (Miniflux
   `data-confirm`). For muelle's double confirmation, make the second step a typed-name form on its own
   page or an inline `<form>`, still without a modal. Destructive links stay grey until armed, not red at
   rest.
8. **Visited-link grey** (HN) works for read-mostly drill-downs such as the job log list and the audit
   log: the operator sees which logs they already opened.
9. **Key/value tables like HN `/user`** for inventory, slot details and cache metrics: grey label column,
   value column, no borders, tight rows.
10. **Keyboard map like Miniflux:** `g d` dashboard, `g j` jobs, `g a` alerts, `g l` audit log, `j/k`
    move through rows, `o` open, `?` help. Use a small progressive JS file that the UI works without.
11. **Log display:** monospace, `white-space: pre-wrap; overflow-wrap: anywhere` (HN `pre`), on a faint
    #f6f6f6 background with a 1px #ddd border (Miniflux code). Do not use a terminal-black box.
12. **Size budget as a design constraint:** aim for HN/Pinboard scale (under 20 KB CSS, under 10 KB JS,
    no web fonts, no icon font). Prefer system-ui like Miniflux (it ages better than Verdana or
    Helvetica) with a monospace stack for hashes, versions and paths.
13. **Tables like Miniflux's** for releases, backups and jobs: `border-collapse`, 1px #ddd, padding 5px,
    th weight 400, row hover #f9f9f9.
14. **Mobile:** follow Miniflux, where the same markup gets a narrower column, nav collapses behind the
    logo and the action rows wrap. Do not ship separate phone stylesheets as Pinboard does.

## What to avoid

- HN's **7pt meta text** and fixed pt sizes: too small and not scalable. Keep meta at or above 0.8rem
  (about 12-13px).
- HN's **table-for-layout markup** and inline `bgcolor` and `width` attributes. Use tables only for
  tabular data, which muelle has plenty of.
- Pinboard's **fixed 1050px float layout** and its split per-device stylesheets.
- HN's **unstyled login page** and missing focus styles. Muelle needs visible `:focus-visible`, not
  `outline: 0` (Miniflux replaces it with a 1px dotted outline, which is acceptable).
- Miniflux's **Bootstrap-2 glow on inputs and its blue gradient-era primary button** (#4d90fe). They look
  dated next to the rest. A plain bordered button fits better.
- Miniflux's **three lines per item** (title, meta, actions) for the dashboard. It costs height. Put
  actions on the detail page or at the end of the meta line instead.
- **Brand-colour bars** like HN's orange header: these sites own their accent. muelle should stay neutral
  (no logo colour) so it does not look like any operator's brand.
