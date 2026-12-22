+++
title = "Deploy worker robustness: atomic redeploy, orphan slots, unbounded state, archive details"
type = "bug"
origin = "explore"
created = 2026-12-17
labels = []
prs = []
+++

Found while checking the specs against the code. Capabilities: `deploy/artifact-deployment`, `deploy/environments`. The behaviour below is not promised by the specs until fixed or decided.

- **Redeploy of the served commit is not atomic** (`src/muelle/worker.py:113-115`). `shutil.rmtree(release)` then `rename` while `current` points at `releases/<sha>`: visitors get 404 or partial files, and a crash in between leaves `current` dangling. Hit by re-run workflows and by redeploying `next` of an unchanged commit. Fix: a unique release directory per deploy and repoint `current`, pruning older ones.
- **A failed first deploy leaves an orphan slot** (`worker.py:96-97`, `150-159`). The slot has `releases/` but no `meta.json` or `current`: it counts for preview count pruning (mtime 0, evicted first), is invisible to teardown (matches on the `branch` in `meta.json`) and to the listing, and only goes by TTL or count. Fix: build in a temp area or remove the slot on failure.
- **`status/`, `jobs/`, `log/` are never pruned** by muelle (tmpfiles ages them out after 30 days, `nix/modules/core/default.nix:188-191`, but `pending/` has no age, see [[053]]). The replay gate (each id once) relies on status files existing. Decide: prune older than twice `maxSkew` is safe for the gate, or state that they grow.
- **Zip artifacts lose the exec bit** (`src/muelle/archive.py:53`, `76-84`): `ZipFile.extractall` ignores `external_attr`, so the 755 rule only applies to tar. Set modes from `external_attr` or document it.
- **Download retry misses `http.client.HTTPException`** (`src/muelle/download.py:276`): an `IncompleteRead` on a truncated body becomes "internal error" and is not retried. Add it and map to `DownloadError`.
- **A SIGKILLed or never-started worker leaves the job `queued`** (`worker.py:30-31`, `215-225`; `receive.py:249-265`): the listing hides it after 1 h but the status stays. The spool file is deleted before processing (`worker.py:209`), so a crash loses the job. Wrap `detach_worker` setup in the same failure recording.
- **Two clocks for "newest preview"**: `worker.py:137` and `prune.py:46` rank by mtime of `meta.json`, `prune.py:135-148` expires by `deployed_at`. Use `deployed_at` everywhere. Also the pruning logic is duplicated (`worker.py:135-137`, `prune.py:46-49`): one `prune_slots(config, site)`.
- Message of the duplicate preview apex assertion does not name the sites (`nix/modules/static/default.nix:176-190`).

Related: [[043]].
