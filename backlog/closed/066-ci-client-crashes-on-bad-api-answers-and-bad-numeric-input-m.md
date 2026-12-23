+++
title = "CI client: crashes on bad API answers and bad numeric input, misleading messages"
type = "bug"
origin = "explore"
created = 2026-12-17
labels = []
prs = []
closed = "implemented"
closed_at = 2026-12-23
+++

Split from [[047]] so that it can be fixed on its own. Capability: `deploy/ci-action`.

- **A GitHub API answer that is not JSON crashes the step** (`src/muelle/client.py:246-259`). `Deployment._api` catches only `OSError` and HTTP >= 300; invalid JSON on a 2xx raises `ValueError` and non-object JSON raises `AttributeError`, so the "best effort" reporting of GitHub Deployments does not hold. Catch `ValueError` and require an object.
- **`http.client.HTTPException` escapes** (`client.py:315`): `IncompleteRead` or `BadStatusLine` is not an `OSError`, so an announce or abort that should only warn can fail the build. Catch `(OSError, http.client.HTTPException)` in one place.
- **A transport failure is reported as "muelle rejected the request (0)"** (`client.py:323-326`). Say the host is unreachable when the code is 0.
- **Bad numeric input gives a traceback** (`client.py:165-166`): `int(MUELLE_TIMEOUT)` and `float(MUELLE_POLL_INTERVAL)` raise `ValueError`, while `main()` catches only the client's own error. Convert them to it.
- **An `ignored` abort is reported as "abort recorded"** (`client.py:321`): parse the answer and say it was ignored (still exit 0).

Done when: each case is handled as described and covered by a unit test of the client.
