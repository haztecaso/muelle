+++
name = "wordpress-vhost-hardening"
description = "Close the page cache, purge, image header and PHP deny gaps of the WordPress vhost, and make the mu-plugins unit run as the site's user and re-run hourly."
created_at = "2026-12-23T01:50:41Z"
backlog = [55, 56]

[created_by]
tool = "Claude Code"

[created_by.model]
name = "Claude Sonnet"
version = "5.5"
reasoning_effort = "low"
+++

# WordPress vhost hardening

## Goal

Stop the page cache replaying cookies to other visitors, make the purge and image locations behave as specified, serve plugin and theme PHP, and stop a root unit from following links planted in a tree the site controls. The behaviour the specs promise for the mu-plugins unit becomes the behaviour the code has.

## Decisions

- The mu-plugins link step runs as `User = appName`, like the wp-config unit (instead of refusing symbolic links as root: a check then use is racy, and the site's user can only damage its own files).
- The page cache purge needs the nginx-owned cache directory, so it is a separate `ExecStartPost=+` step. The link step tells it that something changed with a marker file in the unit's runtime directory.
- The unit gets `startAt = "hourly"` (instead of a `.path` unit on `wp-content`: simpler and it matches the daily wp-config unit). The docs say "every hour", not "on every activation".
- New host assumption, stated in the spec delta: `wp-content` is writable by the site's user.
- `Set-Cookie` is removed from `fastcgi_ignore_headers`; `Cache-Control` and `Expires` stay ignored, so a cached page gets the cache time and not the application's.
- The purge location becomes `~ ^/purge(/.*)`, and `::1` is allowed.
- The image location repeats the site's `headers` and drops `Cache-Control "private"`. `.avif`, `.svg`, `.woff` and `.woff2` join the long-expiry location (no converter for them).
- The PHP deny rule is split: `uploads|files|cache|upgrade` anywhere, and `wp-includes` except `js/tinymce/wp-tinymce.php`. `wp-config.php`, `readme.html` and `license.txt` stay denied anywhere in the path (a stray copy in a subdirectory is denied too).
- No option, default or CI action change: `action.yml`, `muelle.client` and `muelle.protocol` are unchanged. No `mkRemovedOptionModule`.
- Out of scope: the rest of 056 (`post_max_size` margin, `disable_functions` without isolation, inventory `core` split and the maintenance status parse, core image sizes, `opcache.fast_shutdown`, duplicated `additionalModules`, `prod` and `next` as site names), an option to disable the wp-config unit, and the security headers of item 033. A new backlog item keeps the remainder of 056.

## Phases

### Phase 1: Page cache and purge

A site with caching never shares a response that sets a cookie, and the purge location matches only `/purge/...` at the start of the path, from IPv4 or IPv6 loopback.

**Tests**

- `tests/eval.nix` (`cache-purge` case, around line 573): the cache location does not ignore `Set-Cookie`; the purge locations are `~ ^/purge(/.*)` and `/purgeall`; the check allows `::1`.
- `tests/vm.nix` (the cache block around line 328): a page that sets a cookie is never a HIT; `/blog/purge/x` is served by the site, not 403; the purge still answers 200 from the host.

- [x] Edit `nix/modules/wordpress/vhost.nix`: drop `Set-Cookie` from `fastcgi_ignore_headers`; anchor the purge location; allow `::1` in `purge`.
- [x] Update the eval and VM tests above.
- [x] Open a backlog item for the remainder of 056 with `scripts/backlog new --origin explore` (body from stdin, the out-of-scope list above), so closing 056 on archive loses nothing.
- [x] Run `scripts/check run` (the checks the changed files require, up to tier 1) and check the phase's behaviour. Fix issues if any.

### Phase 2: Images, fonts and PHP deny rules

Images and fonts carry the site's headers and a shareable cache lifetime, and plugin and theme PHP entry points are served again while PHP in writable directories and `wp-includes` stays denied.

**Tests**

- `tests/eval.nix`: the image location sets no `private` and repeats the site's headers; the long-expiry location covers the new extensions; the deny locations are the narrowed regexes plus the `wp-tinymce.php` exception.
- `tests/vm.nix`: `wp-content/uploads/x.php` and `wp-includes/probe.php` answer 403; a plugin PHP file runs; an image carries the site's header.

- [x] Edit `nix/modules/wordpress/vhost.nix` (image location, static assets regex, deny rules). Copy how the site's `headers` are rendered at server level.
- [x] Update the eval and VM tests above.
- [x] Run `scripts/check run` (the checks the changed files require, up to tier 1) and check the phase's behaviour. Fix issues if any.

### Phase 3: mu-plugins unit as the site's user, re-run hourly

The unit links and removes as the site's user, re-runs every hour, and the cache purge stays privileged and separate.

**Tests**

- `tests/eval.nix` (around line 447): the unit has `User = appName`, a timer, and a post step with the `+` prefix only when `caching.enable` is on.
- `tests/vm.nix` (around line 366): delete a link and start the timer's service as the timer would, the link is back; a `mu-plugins` symlink to a root-owned directory makes the unit fail and leaves the target untouched; the cache is emptied after a change.

- [x] Edit `nix/modules/wordpress/mu-plugins.nix`: `User`/`Group`, `startAt = "hourly"`, the sandbox of the wp-config unit in `nix/modules/wordpress/hardening.nix`, a runtime directory for the marker, the purge as `ExecStartPost=+`; fix the header comment.
- [x] Update the eval and VM tests above.
- [x] Update the docs that say "on every activation" or "as root": `docs/src/guides/wordpress.md` (around line 82) and `docs/src/explanation/host-contract.md` (around line 59).
- [x] Run `scripts/check run` (the checks the changed files require, up to tier 1) and check the phase's behaviour. Fix issues if any. Ask before running the NixOS VM tests.

## Next step

Run `/openspec-apply-change` to implement the first phase.
