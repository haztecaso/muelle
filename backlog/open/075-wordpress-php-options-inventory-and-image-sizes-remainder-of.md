+++
title = "WordPress PHP options, inventory and image sizes: remainder of 056"
type = "bug"
origin = "explore"
created = 2026-12-23
labels = []
prs = []
+++

What is left of [[056]] after the change `wordpress-vhost-hardening` (page cache and `Set-Cookie`, purge location, image location, PHP deny rule). Capabilities: `sites/wordpress-hosting`, `sites/wordpress-hardening`. Not promised by the specs until fixed or decided.

- **`post_max_size` equals `upload_max_filesize`** (`nix/modules/wordpress/php.nix`), so a file just under the limit fails on multipart overhead. Give `post_max_size` a margin.
- **`disable_functions` is ignored when isolation is off** although it is an option under `isolation` and its description does not say so. Move it out of `isolation` or document it.
- **Inventory `core` merges version and updates into one section** (`src/muelle/wordpress.py`), so a failing `check-update` hides the version; offline `check-update` succeeds with an empty list, indistinguishable from "up to date". Split `core.version` and `core.updates`. `maintenance status` is parsed from English text: use the exit code of `wp maintenance-mode is-active`.
- **Image sizes**: `remove_image_size` only removes sizes added with `add_image_size`; core sizes (`thumbnail`, `medium`, `medium_large`, `large`) are accepted by the option type but ineffective. Reject or document them.
- `opcache.fast_shutdown` has been dead since PHP 7.2; `additionalModules` is set per site and duplicated in `vhost.nix` (`tests/eval.nix` pins the duplicates); `prod` and `next` are rejected as WordPress site names though only static slots clash (`registry.nix`).
- No option disables the wp-config unit (it exists for every site).

Related: [[043]], [[033]].
