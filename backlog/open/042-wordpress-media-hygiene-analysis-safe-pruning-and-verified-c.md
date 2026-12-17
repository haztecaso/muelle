+++
title = "WordPress media hygiene: analysis, safe pruning and verified cleanup"
type = "idea"
origin = "manual"
created = 2026-12-11
labels = [
    "enhancement",
]
github = 92
+++

## Context and goal

WordPress media libraries grow without bound, and most of the weight is not what the editor uploaded. On a real multi-site host, the generated thumbnails were 55-70 % of the image bytes on every site, and one site went from 17 GB to 7 GB of uploads (and 9 GB to 3 GB of WebP/AVIF copies) after a manual cleanup. Doing it by hand was slow and risky: the cleanup that ships with a page-builder theme flagged 44 % of the library as unused, and its list included the site icon, so deleting it silently broke the favicon.

Goal: a **media hygiene** capability per WordPress site: report where disk goes, prune what is provably unused, and verify that nothing broke, with a safety model that makes mistakes recoverable. It extends the disk usage of [[026]] and the wp-cli integrations of [[027]], uses backup previews ([[023]]) as staging, the checks framework ([[025]]) as the verification gate, and the partial-restore question left open in [[024]].

Related: [[021]], [[022]], [[023]], [[024]], [[025]], [[026]], [[027]].

## What the manual run showed

Three kinds of work with very different risk:

1. **Analysis, read-only (low risk).** Disk breakdown by directory and by thumbnail size; sizes registered vs sizes the front end actually serves (crawl of the sitemap and `srcset`, plus access logs); orphan WebP/AVIF files without an original; files in `uploads/` that no attachment references; tables and post types left by uninstalled plugins.
2. **Thumbnail pruning (medium risk, highly automatable).** Delete the files of sizes nobody serves, remove them from `_wp_attachment_metadata`, delete their WebP/AVIF copies, and stop generating them. Needs protection for files shared between sizes.
3. **Deleting "unused" attachments (high risk).** "Unused" depends on every theme, builder and plugin that stores attachment references somewhere WordPress core cannot see. False positives found: the site icon (an option holding a bare ID), and a flipbook plugin's cover stored as a nested `post_ID`. Not safe to automate.

Findings that shaped the proposal:

- Core registers `1536x1536` and `2048x2048` on every site, and the page builder in use registers its own width-based sizes and does not use them. No setting disables them; it takes a hook in PHP (a must-use plugin is the update-proof place).
- A WordPress site can hold ~12 generated files per image, and a usage scan took several minutes of CPU on a production host.
- Restoring one file from a borg archive and re-creating its attachment (same ID) from the database dump is a few commands, but it is exactly the "uploads only" partial restore [[024]] lists as an open decision. `mariadb-dump` writes one row per line, which matters if rows are extracted by grep.
- Other sites on the same host showed the same pattern with different plugin sets (folder plugins, WebP converters, multilingual plugins, PDF viewers), and some sites did not answer to wp-cli at all, so any per-site step must tolerate failure.

## Initial proposal (to review)

**Actions** (new whitelisted helper actions in `wordpress.py`, run as the site user; long ones as jobs through `jobs.py` and the executor):

- `media-report` (read-only): disk by directory and by size, sizes in use vs registered, orphans, leftover tables. Also feeds the inventory of [[026]].
- `media-plan`: produces a plan (a stored JSON with an id) of file deletions and metadata edits for a chosen scope. Never touches data.
- `media-apply <plan-id>`: executes a plan after explicit confirmation. Re-validates each item at apply time (file still exists, attachment unchanged since the plan), then moves files to a **quarantine** directory with a retention period instead of unlinking; a later purge frees the space. Audit log per run.

**Safety model:**

- Dry-run by default; the plan is the unit of review and of audit.
- Quarantine instead of `unlink`, so a mistake is undone by moving files back, without a backup restore.
- Pre-apply gate ([[025]]): crawl the sitemap and check every asset the pages reference, before and after. Also cross-check the plan against the set of files served, URLs hard-coded in posts/meta/options, and recent access-log traffic to the sizes being removed.
- A protected-IDs set that is never listed as deletable: `site_icon`, `custom_logo`, header/background images, widget and `theme_mods` references.
- Run `media-plan` against a **backup preview** ([[023]]) and apply to production only the verified plan, so the expensive scan never loads the production host.

**Partial restore.** `muelle backup restore-file <site> <path>...` extracts paths from a site's archive without mounting it, and optionally re-creates the attachment with its original ID from the archived dump. Proposed as the "uploads only" answer for [[024]].

**Declarative image sizes** (optional). A site option such as `imageSizes.disable = [ "1536x1536" "2048x2048" ]` that muelle turns into a must-use plugin. It writes inside the site's `root`, so it touches the host contract.

## What is generic and what is builder-specific

**Generic, works for any WordPress:**

- Disk breakdown, crawl verification, sizes served vs sizes present.
- Thumbnail pruning mechanics: metadata editing, shared-file protection, WebP/AVIF counterparts, disabling generation.
- Orphan detection, leftover tables and post types, quarantine, partial restore, backup-preview staging.
- WordPress-core references (`site_icon`, `custom_logo`, theme mods, widgets, post content, meta, options): the **base adapter** for "is this attachment referenced".

**Builder- or plugin-specific, behind adapters:**

- Reference discovery for a page builder: for the Lay Theme, layouts stored as JSON in post meta, custom elements, custom fields, per-plugin option keys. Reusing the theme's own scanner headlessly is possible (Lay Theme 11.3.9+) but depends on internal classes, so it is brittle.
- The builder's size policy: which of its registered sizes the front end uses, and its page cache to purge afterwards.
- Plugin-specific storage: folder plugins keep assignments in custom tables (a restore loses them), WebP converters keep a mirror tree with their own naming, flipbook/PDF plugins keep attachment references in nested or custom-table data.

Proposed shape: an adapter interface (`references(site)`, `sizes_in_use(site)`, `protected_ids(site)`, `purge_cache(site)`), one base adapter for core, one per builder, one per plugin family, enabled per site. One adapter until a second is needed, as ADR 0001 prescribes.

## Scope tiers

- **Tier 0:** report only. Safe to ship first and useful on its own.
- **Tier 1:** thumbnail pruning and orphan removal, with plan, quarantine and verification gate.
- **Tier 2:** "unused attachments" as **candidates plus quarantine only**, never automatic deletion, and only with a builder adapter that declares itself complete.

## Open decisions

- Quarantine retention and where it lives (same filesystem, excluded from backups?).
- Adapters per builder from the start, or generic heuristics only with a human review step.
- Declarative image sizes through the module, or documented as a manual must-use plugin.
- Is tier 2 in scope at all?
- How the plan reaches production from a preview (shared state, executor transfer), and how to detect that production changed after the backup it was planned on.
- Whether the checks framework ([[025]]) owns the crawl, or this feature ships a minimal one.
- Whether the partial restore belongs here or in [[024]].

## When starting this issue

- [ ] Refresh this issue's context with what the blocking issues actually resolved and implemented.
- [ ] Review ADR 0001 (decoupling): does this phase couple something new, or is it time to decouple something?
- [ ] Review `docs/src/explanation/host-contract.md` and update it with any new host assumption.
- [ ] Resolve the open decisions above (or record why they are deferred) before implementing.

## Comments

### 2026-12-12T14:36:28Z

First slice implemented in PR #93: WordPress hardening as managed must-use plugins.

**Design.** Two per-site options write mu-plugins from the nix store into `wp-content/mu-plugins`, linked by a oneshot unit (`muelle-wp-mu-plugins-<appName>`) on every switch:

- `hardening.restUsers` (default `true`): anonymous visitors cannot enumerate users (`/wp/v2/users`, `?rest_route=`, `?author=N`, authors sitemap). The rest of the REST API stays open, because themes, form plugins, oEmbed and plugin crons rely on it without a session.
- `imageSizes.disable`: stop generating unused sizes (the thumbnail-pruning follow-up of this issue; deleting the thumbnails already on disk is not part of it).

**Decisions and findings.**
- A mu-plugin, not an nginx rule: nginx only sees the session cookie, it cannot validate it. WordPress can. An nginx `location` would only save PHP work for bots, so it is left out.
- The link is restored on the next switch, and removed if the option is turned off (only when it points into the store).
- **Page cache:** a cached `200` of `/wp-json/wp/v2/users` (no query string, so not covered by `skip_cache`) kept being served after the plugin was active. The unit therefore empties the site's FastCGI cache directory whenever it changes a link. Any future module that changes what WordPress answers has to do the same.
- Tried by hand first on several live sites before writing the module; no regression in language switchers, oEmbed, form endpoints or webp conversion crons.

**Still open from this issue:** the outcome check (an anonymous request must get 404 after a deploy) waits for [[025]]; thumbnail pruning with quarantine, the unused-attachments analysis and the Lay-specific parts are not started.
