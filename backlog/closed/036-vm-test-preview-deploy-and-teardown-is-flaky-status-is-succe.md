+++
title = "VM test \"preview deploy and teardown\" is flaky: status is success before the listing is refreshed"
type = "bug"
origin = "bug-report"
created = 2026-12-10
github = 82
prs = [
    90,
]
closed = "implemented"
closed_at = 2026-12-11
+++

The VM test subtest **"preview deploy and teardown"** is flaky: it passed locally, and failed once on a GitHub runner in PR #81 (a change that does not touch previews) until the failed job was re-run.

## Symptom
```
File "<string>", line 142, in <module>
AssertionError: <!doctype html> ... muelle previews ... 2 deployment(s) ...
```
The assertion is the last one of the subtest, after the teardown:

```python
id, _ = post("demo", {"action": "teardown", "env": "preview", "branch": "feat/x"}, "deadbeef")
wait_status(id)
...
page = machine.succeed(f"curl -skf {RESOLVE} -H 'X-Gate: open' https://muelle.test/")
assert url not in page and "next-demo.muelle.test" in page, page
```
(`tests/vm.nix`, "preview deploy and teardown"). The page still listed the removed preview.

## Cause
`worker.process` writes the job's `success` status **inside the site lock** and refreshes the listing **after** it (`src/muelle/worker.py`, `state.write_status(job.id, "success", ...)` then `refresh_index(config)`). `wait_status` returns as soon as it reads `success`, so the test (and any client) can fetch the listing before it is rewritten. A slow runner loses the race; a fast machine usually wins it.

It is not only a test problem: the status endpoint is the completion signal for CI, and `success` does not yet mean that the listing shows the result.

## Proposal
1. **Code:** refresh the listing before writing `success` (inside the lock, `refresh_index` is already best effort and must not fail the job), so `success` means the job is done and visible. The failure path (`refresh_index` after writing `failure`) is the same shape and can follow it. Add a unit test of the order.
2. **Test:** also make the VM test tolerate a slow listing with a bounded wait on the page (a `wait_until`/retry helper, like `wait_status`), instead of one read; any other subtest that reads the listing right after `wait_status` has the same exposure (the deploy check just above it, `assert url in page`).

Whether to do both or only the first is open: the second keeps the test robust if the listing ever becomes asynchronous on purpose.

## Acceptance
- The subtest passes 20 times in a row on a loaded runner (or under `taskset`/stress locally).
- `success` in a job's status implies the listing reflects it.

## Comments

### 2026-12-11T10:37:04Z

Related to [[041]] (files derived from other state): same family of problem, the listing lags the job status. This issue stays on its own as a small fix.

### 2026-12-11T11:23:36Z

Implemented in the PR for [[041]] with one departure from the proposal: refreshing the listing before writing `success` alone would list the job as still deploying (the listing reads the job's status), so `index.write` now takes the outcome of the jobs about to settle and shows them as finished. The failure path follows the same order. The VM-test retry is not needed.
