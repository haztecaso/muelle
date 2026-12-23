## v4.6.1 (2026-12-23)

### Fix

- **host**: harden the WordPress vhost and run the mu-plugins unit as the site user

## v4.6.0 (2026-12-23)

### Feat

- **backlog**: add search and --json output
- **backlog**: links between items, dated comments, labels and import provenance
- **openspec**: muelle-spec-plan schema, project config and glossary
- **release**: scripts/land and scripts/release
- **checks**: tiered check manifest, scripts/check and generated git hooks
- **backlog**: markdown backlog managed with scripts/backlog
- **wordpress**: hardening.disableFileEdit and hardening.disableFileMods (#98)
- **wordpress**: private wp-config.php and isolated php-fpm pools (#95)
- **wordpress**: managed mu-plugins, hide users from anonymous visitors (#92) (#93)

### Fix

- **nix**: name the sites that share an appName and make the eval test check the right config
- **nix**: check appName, executors, static domains and pending payloads at evaluation
- retry HTTP protocol errors, write the url output only on success, answer stopped false for nothing to stop and close two receiver gaps
- record failed runs, report teardowns without the branch, harden the CI client and drop dead code
- **openspec**: write the steps of a scenario with the keywords the validator reads
- **wordpress**: run php-fpm pools with UMask=0022 (#100)
- **wordpress**: enforce wp-config.php mode with a unit; group hardening options and split the module (#97)

### Refactor

- split the spool into pending payloads and the dump directory, and widen hardening in the glossary
- **backlog**: write frontmatter lists on one line when they fit
