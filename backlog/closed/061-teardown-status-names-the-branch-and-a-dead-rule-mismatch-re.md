+++
title = "Teardown status names the branch and a dead rule-mismatch response code"
type = "bug"
origin = "explore"
created = 2026-12-17
labels = []
prs = []
closed = "implemented"
closed_at = 2026-12-23
+++

Split from [[046]] so that it can be fixed on its own. Capabilities: `deploy/deploy-protocol`, `deploy/environments`.

- **Public status of a teardown carries the branch name** (`src/muelle/worker.py:183`, pinned by `tests/unit/test_worker.py:142` and `test_cli.py:83`), contradicting `docs/src/explanation/security.md:50-53` ("never branch names") and the comment at `state.py:55-56`. Use `teardown done`; the branch stays in `jobs/`. The hook teardown also does not report how many previews were removed (the CLI does): `removed N preview(s) of <branch>` would fit once the branch is out.
- **Every rejection is HTTP 500**, and `trigger-rule-mismatch-http-response-code = 403` (`nix/modules/core/units.nix:42`) is dead for HMAC mismatches. Drop the dead option and leave the status code of a rejection unspecified (a thin wrapper that answers 4xx stays in [[046]]).

Done when: the status message of a teardown holds no branch name and reports the number of previews removed, the tests that pinned the old text are updated, the public status is stated in the spec as free of branch names, and `units.nix` no longer sets the dead response code.
