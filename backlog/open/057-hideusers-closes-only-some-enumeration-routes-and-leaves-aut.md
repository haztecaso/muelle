+++
title = "hideUsers closes only some enumeration routes and leaves author ids exposed"
type = "idea"
origin = "explore"
created = 2026-12-17
labels = []
prs = []
+++

Found while checking the specs against the code. Capability: `sites/wordpress-hardening`. The spec is retitled "Some user enumeration routes are closed by default" and promises only the REST users routes, `?author=N` and the authors sitemap (`nix/modules/wordpress/mu-plugins` hardening plugin, `hideUsers`, default on).

Not covered: REST `posts` and other collections still expose the `author` id and `_embedded` author data, `/author/<login>/` archives, oEmbed responses and `?author_name=`. The option name and its description promise more than it delivers. Decide: widen the plugin (strip author ids from REST responses for anonymous visitors, close the other routes) or rename the option and describe it as "closes the usual enumeration routes". The "page cache is emptied" part of turning it off holds only with `caching.enable`.

Related: [[055]], [[043]].
