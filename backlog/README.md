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
  (a TOML date), optional `blocked_by = [3]`.
- `scripts/backlog new` with no options opens `$EDITOR` on a template (`backlog/new.md`),
  validates it when you close the editor and saves it, named after its title; with `--title` it is
  non-interactive (this is what agents use).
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
