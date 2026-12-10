# Sample data for the prototypes

Synthetic: ten sites (two static and eight WordPress, six of them with the page cache on, a few GB each), one
site with an integrity problem, one with a stale backup, one failed deploy. Every name and value is invented. Domains are `*.test`. Reference "now": 2026-12-10 18:30 UTC.

## Host

- Host name: `muelle.example.test`, operator `operator` (identity from the reverse proxy)
- Disk 122 GB of 200 GB (61%). Backups in the last 24 h: 7 of 8 sites ok.
- Inventory snapshot generated 14 min ago.

## Sites

| Site | Kind | Prod | Other slots | Last backup | Updates | Cache hit | Disk |
|------|------|------|-------------|-------------|---------|-----------|------|
| notebook.test | static | v2.14.0 `8e1c0d4`, deployed 3 d ago | next `5b77e2a`; preview `a3f9c21` deploying; preview `91d0f3e` expires in 2 h 40 m | n/a | n/a | n/a | 84 MB |
| zine-archive.test | static | v1.3.2 `1fe4a90`, deployed 12 d ago | next: last deploy failed yesterday | n/a | n/a | n/a | 1.2 GB |
| atelier-ruiz.test | wordpress | WP 6.7.1 | none | 5 h ago | 3 (core, 2 plugins) | 88% | 3.4 GB |
| kettle-reviews.test | wordpress | WP 6.7.2 | none | 6 h ago | 0 | 81% | 18.9 GB (db 420 MB) |
| semana-larga.test | wordpress | WP 6.7.2 | none | **3 days ago, stale** (threshold 26 h) | 1 plugin | 92% | 6.1 GB |
| la-alameda.test | wordpress | WP 6.7.1 | none | 5 h ago | 2 (core, 1 theme) | 76% | 9.8 GB |
| taller.la-alameda.test | wordpress | WP 6.7.2 | none | 5 h ago | 0 | 69% | 2.2 GB |
| gabriela-sanz.test | wordpress | WP 6.7.2, **core checksum mismatch** | none | 5 h ago | 0 | cache off | 14.7 GB |
| equis-studio.test | wordpress | WP 6.7.2 | none | 5 h ago | 0 | 85% | 4.0 GB |
| porfa.notebook.test | wordpress | WP 6.7.2 | none | 5 h ago | 0 | cache off | 0.9 GB |

## Needs attention (derived; superseded: see DECISIONS.md, round 8, and the prototypes: three alerts, named "alerts")

1. critical, gabriela-sanz.test: core checksum mismatch, 1 modified file (`wp-includes/version.php`), found 2 h ago
2. warning, semana-larga.test: last backup 3 days ago (threshold 26 h)
3. warning, 6 updates pending on 3 WordPress sites (core 6.7.1 to 6.7.2 on 2 sites)
4. warning, zine-archive.test: last deploy to next failed (artifact sha256 mismatch), yesterday 18:02
5. info, notebook.test: preview `91d0f3e` expires in 2 h 40 m

## Jobs (newest first)

Steps of a deploy: `download`, `verify`, `extract`, `switch`, `prune`. States: queued, running, ok, failed.

| Id | Action | Target | Ref | Trigger | Started | Duration | State | Steps |
|----|--------|--------|-----|---------|---------|----------|-------|-------|
| 1042 | deploy | notebook.test / preview `a3f9c21` | `feat/reading-list` | ci | 41 s ago | running | running | download ok, verify ok, extract running |
| 1041 | inventory | all sites | | timer | 14 min ago | 38 s | ok | |
| 1040 | deploy | notebook.test / next `5b77e2a` | `main` | ci | 2 h ago | 19 s | ok | all 5 ok |
| 1039 | backup | atelier-ruiz.test | | timer | 5 h ago | 4 min 12 s | ok | dump ok, files ok, archive ok |
| 1038 | backup | kettle-reviews.test | | timer | 6 h ago | 11 min 40 s | ok | dump ok, files ok, archive ok |
| 1037 | backup | semana-larga.test | | timer | 3 days ago | 2 min 3 s | failed | dump failed (repository locked) |
| 1036 | prune | all sites | | timer | 15 h ago | 6 s | ok | removed 4 releases, 1 expired preview |
| 1035 | deploy | zine-archive.test / next `c40b8e1` | `main` | ci | yesterday 18:02 | 3 s | failed | download ok, verify failed (sha256 mismatch) |
| 1034 | deploy | notebook.test / prod `8e1c0d4` | `v2.14.0` | ci | 3 days ago | 21 s | ok | all 5 ok |
| 1033 | rollback | zine-archive.test / prod to `9a21d7c` | | operator | 5 days ago | 2 s | ok | switch ok |
| 1032 | deploy | zine-archive.test / prod `1fe4a90` | `v1.3.2` | ci | 12 days ago | 17 s | ok | all 5 ok |
| 1031 | restore | kettle-reviews.test | archive `2026-11-28 03:10` | operator | 12 days ago | 14 min 2 s | ok | safety backup, files, database, checks |

## Job 1035 (failed) detail

Log, last lines, as the worker would write them:

```
18:02:11 job 1035 deploy zine-archive.test next c40b8e1 (branch main, trigger ci)
18:02:11 step download: GET artifact 884213 (zine-archive-site.zip, 48.1 MB)
18:02:13 step download: ok, 48.1 MB in 1.9 s
18:02:13 step verify: sha256 expected 5d1f0c...e8a2 got 91bb7e...03d4
18:02:13 step verify: failed: artifact sha256 mismatch
18:02:13 job 1035 failed in 3 s, nothing was changed
```

## Releases of notebook.test, prod (newest first)

| Release | Ref | Deployed | Size | Files | State |
|---------|-----|----------|------|-------|-------|
| `8e1c0d4` | `v2.14.0` | 3 days ago | 84 MB | 1,204 | current |
| `d2a77f0` | `v2.13.2` | 19 days ago | 83 MB | 1,198 | kept |
| `6b1e9c3` | `v2.13.1` | 26 days ago | 83 MB | 1,198 | kept |
| `f03a1d8` | `v2.13.0` | 41 days ago | 81 MB | 1,170 | kept |

## Backups of kettle-reviews.test (newest first)

| Archive | Taken | Size | Result |
|---------|-------|------|--------|
| `kettle-reviews.test-2026-12-10T12:10` | 6 h ago | 17.8 GB | ok |
| `kettle-reviews.test-2026-12-09T12:10` | 1 day ago | 17.8 GB | ok |
| `kettle-reviews.test-2026-12-08T12:10` | 2 days ago | 17.7 GB | ok |
| `kettle-reviews.test-2026-12-01T12:10` | 9 days ago | 17.5 GB | ok, kept weekly |
| `kettle-reviews.test-2026-11-28T03:10` | 12 days ago | 17.4 GB | ok, restored on 2026-11-28 |

## Audit log (newest first)

| When | Who | Action |
|------|-----|--------|
| 5 days ago | operator | rollback zine-archive.test prod to `9a21d7c` |
| 12 days ago | operator | restore kettle-reviews.test from `2026-11-28T03:10` |
| 12 days ago | operator | promote notebook.test next `f03a1d8` to prod |

## Alerts (open)

| Raised | Severity | Subject | Message |
|--------|----------|---------|---------|
| 2 h ago | critical | gabriela-sanz.test | core checksum mismatch: `wp-includes/version.php` |
| 3 days ago | warning | semana-larga.test | last backup older than 26 h |
| yesterday | warning | zine-archive.test | deploy to next failed: sha256 mismatch |
| 6 h ago | warning | 3 sites | 6 updates pending |

## Cache metrics of atelier-ruiz.test (last 24 h)

Hit 88%, miss 6%, bypass 5%, expired 1%. Cache size 410 MB of 1 GB, 3,820 entries. Purges: 4, last one 2 h ago.
Bypass reasons: logged-in cookie 52%, query string 21%, wp-admin 14%, POST 9%, feed or sitemap 4%.
