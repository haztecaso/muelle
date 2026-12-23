+++
title = "Rewrite the documentation from the specs and retire the ADRs"
type = "task"
origin = "explore"
created = 2026-12-17
labels = []
prs = []
+++

The documentation under `docs/src` predates the specs and the glossary, and it disagrees with the code in places. Once the first specs are archived, rewrite it from them and drop what the specs and the glossary now say better.

Goal: the documentation says what the specs say, in the language of `GLOSSARY.md`, and nothing else claims to be the source of truth.

- [ ] A guide of high-level use (what muelle does, what the operator sets up, what CI does), written from the specs of `deploy`, `previews`, `sites`, `backups` and `operations`.
- [ ] Retire the ADRs (`docs/src/explanation/decisions/`): move what is still true to a spec requirement or a glossary entry, and drop the rest.
- [ ] Clean the `docs/...` references in the backlog items 001 to 043, which cite pages that will move or vanish.
- [ ] Fix the statements already known to be wrong:
  - the site helper has four WordPress actions (`inventory`, `maintenance`, `dump` and `cleanup`), not only `inventory` (`architecture.md`);
  - "restores and previews of backups arrive in later releases" (`guides/backups.md`) while backup previews exist;
  - the operating guide omits the commands `backups`, `preview` and `certs`, and the timers of backups, the backup inventory and the preview sweep (`guides/operating.md`);
  - `inventory` exits 1 also when named sites fail without `--refresh` (`guides/operating.md`);
  - "NixOS 26.11 or later" (`explanation/host-contract.md`) is a convention that nothing checks;
  - the mu-plugins are linked on every activation (`guides/wordpress.md`, `explanation/host-contract.md`) only when the unit's options change or it is restarted, see [[055]];
- [ ] Check every option description that links to a guide that moves.

The pages are written from the specs of `baseline-specs` (archived) and [[061]] (done) made the public status claim true, so nothing blocks this. Related: [[043]].
