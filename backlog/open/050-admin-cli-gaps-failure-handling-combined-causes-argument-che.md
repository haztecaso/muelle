+++
title = "Admin CLI gaps: failure handling, combined causes, argument checks, messages"
type = "bug"
origin = "explore"
created = 2026-12-17
labels = []
prs = []
+++

Found while checking the specs against the code. Capability: `operations/admin-cli`. The spec state only what holds today; the following is left out until fixed.

- **A failed host action does not rebuild the listing and non-CLI errors show a traceback** (`src/muelle/cli.py:149-153`, `328`): `index.write` runs only after the action succeeds, and only `CliError` and `PreviewCmdError` are caught, so an `OSError` from `rm` or `prune`, a `BackupError` or an `InventoryError` ends as a traceback. Rebuild in `finally` and catch these in `run`.
- **`muelle jobs <site>` misses a multi-site prune** (`cli.py:176`, `105`): the prune job's `site` is the comma-joined list and `jobs` matches on equality. Record one job per site or match on membership.
- **`muelle backups` names only one cause per site** (`cli.py:200-213`): a site that is both stale and has a failed last run is named only as having no recent backup. Compute each list independently.
- **`muelle status` prints `None`** when a deployable site has no production URL (`cli.py:71`).
- **`muelle jobs -n`** accepts 0 (prints nothing) and negative numbers (slices from the end) (`cli.py:106`). Require a minimum of 1.
- **`muelle certs` reports a missing `--dir` or missing `openssl` as "openssl failed: [Errno 2]..."** (`src/muelle/certs.py:507-508`); `--days` is unchecked. Separate the cases. Through the `muelle` wrapper (which runs as the `muelle` user) the current directory is usually not writable.
- **Preview command messages**: the site, kind and archive refusals are mixed into "site X has no WordPress backup to preview" (`preview_cmd.py:55-59`), `--ttl 0` is accepted by the parser, and the TTL is validated after the archive lookup. Reuse the `_site(..., among=...)` style messages of the CLI. See also [[051]].
- **`muelle inventory <site>`** can never refuse for lack of an inventory because every registry site has one (`wordpress/default.nix:36`); the "has no inventory" branch and the unused `InventoryError` handling (`inventory.py:186`, `213`, `path()` at `206`) are dead. Say so in the code or drop them.
- **Redundant double listing rebuild for `prune`** (`prune.py:277` and `cli.py:149`).
- **`prune` with a non-deployable name** raises `KeyError` from `Config.deploy()` (`prune.py:155`) instead of a message.
- **`teardown` of a branch with no previews** succeeds with "removed 0 preview(s)": fine, but unspecified; decide if it should warn.

Related: [[043]], [[049]].
