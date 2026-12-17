+++
title = "Spool files have no age limit"
type = "bug"
origin = "explore"
created = 2026-12-17
labels = []
prs = []
+++

Split from [[053]] so that it can be fixed on its own. Capability: `operations/host-contract`.

- **Spool without an age** (`nix/modules/core/default.nix:189`): `d ${stateDir}/spool 0700 muelle muelle -`. If `spool()` succeeded but the worker never ran (fork failure, killed between), the file with the GitHub token stays forever, beyond the "for that job only" promise of the host contract. Add an age (for example `1d`) or remove stale spool files in `muelle prune`. See also [[045]].

Done when: the spool rule removes files older than a day, with an eval test on the generated rule.
