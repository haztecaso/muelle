# Backlog

Ideas, bugs, notes and explorations as markdown files. There are no GitHub
issues. Manage it with `scripts/backlog` (`--help` for the commands).

- The folder is the state: `inbox/` (captured), `open/` (accepted after triage),
  `closed/` (frontmatter `closed = "implemented"` or `closed = "discarded"`).
- File names are `NNN-slug.md`. Items are referred to by their number (`007`);
  in frontmatter it is an integer, also in the `backlog = [7, 12]` of a change's
  `plan.md`.
- Frontmatter is TOML between `+++` lines: `title`, `type` (bug, idea, task,
  note, exploration, epic), `origin` (explore, manual, bug-report), `created`
  (a TOML date), and optionally `blocked_by = [3]`, `labels = ["roadmap"]` (free
  lowercase tags), `github = 12` and `prs = [34]` (the issue it was imported from
  and the pull requests that resolved it, kept as history).
- Link items with `[[007]]` anywhere in the text (not inside code). `check` fails
  on links to items that do not exist; `show` lists what an item links to and
  what links to it.
- Comments go in a last section `## Comments`, each under a heading with its UTC
  time, `### 2026-12-10T14:03:00Z`, in chronological order. Use headings of level
  4 or deeper inside a comment. `scripts/backlog comment 7 --body "..."` adds one
  with the current time.
- `scripts/backlog new` with no options opens `$EDITOR` on a template (`backlog/new.md`),
  validates it when you close the editor and saves it, named after its title; with `--title` it is
  non-interactive (this is what agents use).
- `scripts/backlog search WORD...` finds items whose title, body or comments contain every word
  (case-insensitive, title matches first; `--all` includes closed ones). `list`, `search` and `show` take
  `--json` for machine-readable output (agents should prefer it).
- Edit items freely; `scripts/backlog check` validates them and runs on commit.

```markdown
+++
title = "Short description"
type = "idea"
origin = "manual"
created = 2026-12-17
+++

Body in markdown.
```
