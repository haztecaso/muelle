+++
title = "WordPress vhost and PHP details: page cache and Set-Cookie, purge location, image headers, deny rules"
type = "bug"
origin = "explore"
created = 2026-12-17
labels = []
prs = []
closed = "implemented"
closed_at = 2026-12-23
+++

Found while checking the specs against the code. Capabilities: `sites/wordpress-hosting`, `sites/wordpress-hardening`. Each point is not promised by the specs until fixed or decided.

- **FastCGI cache ignores `Set-Cookie`** (`nix/modules/wordpress/vhost.nix:85`, `fastcgi_ignore_headers Cache-Control Expires Set-Cookie`): responses that set cookies can be cached and replayed to other visitors. Do not ignore `Set-Cookie`.
- **Purge locations** (`vhost.nix:136-152`): `~ /purge(/.*)` is unanchored, so any URL containing `/purge/` is routed there (remote clients get 403 instead of the site); the allow check is `127.0.0.1` or the server address, so `::1` (localhost over IPv6) is refused. Anchor it (`~ ^/purge(/.*)`) and allow `::1`.
- **The image location drops the server-level headers and sets two Cache-Control values** (`vhost.nix:120-133`): its own `add_header` hides the site's `headers`, and `Cache-Control "private"` next to `expires 365d` defeats shared caches. `.avif`, `.svg` and `.woff` get nothing. Repeat the site's headers in the location and drop `private`. See [[033]].
- **PHP deny rule too broad** (`vhost.nix:88-109`, line 96): `~* /(?:uploads|files|wp-content|wp-includes|akismet)/.*\.php$` denies every PHP file under `wp-content` and `wp-includes`, including plugin and theme entry points, not only uploads; `readme.html|license.txt|wp-config.php` match anywhere in the path. Narrow to `uploads|files|cache|upgrade` or document it as intended. The spec only promises PHP under `uploads`.
- **`post_max_size` equals `upload_max_filesize`** (`wordpress/php.nix:210-211`), so a file just under the limit fails on multipart overhead. Give `post_max_size` a margin.
- **`disable_functions` is ignored when isolation is off** (`php.nix:222`) although it is an option under `isolation` and the description (`options.nix:285-289`) does not say so. Move it out of `isolation` or document it.
- **Inventory `core` merges version and updates into one section** (`src/muelle/wordpress.py:118-123`), so a failing `check-update` hides the version; offline `check-update` succeeds with an empty list, indistinguishable from "up to date". Split `core.version` and `core.updates`. `maintenance status` is parsed from English text (`wordpress.py:138`): use the exit code of `wp maintenance-mode is-active`.
- **Image sizes**: `remove_image_size` only removes sizes added with `add_image_size`; core sizes (`thumbnail`, `medium`, `medium_large`, `large`) are accepted by the option type but ineffective. Reject or document them.
- `opcache.fast_shutdown` (`php.nix:219`) has been dead since PHP 7.2; `additionalModules` is set per site and duplicated (`vhost.nix:18-20`, `tests/eval.nix:580` pins the duplicates); `prod` and `next` are rejected as WordPress site names though only static slots clash (`registry.nix:151-153`).
- Headers for WordPress vhosts: see [[033]].

Related: [[043]].
