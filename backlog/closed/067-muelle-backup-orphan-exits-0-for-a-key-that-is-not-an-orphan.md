+++
title = "muelle-backup orphan exits 0 for a key that is not an orphan"
type = "bug"
origin = "explore"
created = 2026-12-17
labels = []
prs = []
closed = "implemented"
closed_at = 2026-12-23
+++

Split from [[049]] so that it can be fixed on its own. Capability: `backups/site-backups`.

- **`muelle-backup orphan <key>` for a key that is not an orphan prints "no orphan archives" and exits 0** (`backup.py:270-271`) although its docstring says "refused". Exit non-zero when the key is in no destination.

Done when: the command exits non-zero for a key that is not an orphan, covered by a unit test, and the spec says so.
