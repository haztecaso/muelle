+++
title = "Hyphenated appName breaks the MariaDB setup"
type = "bug"
origin = "explore"
created = 2026-12-17
labels = []
prs = []
closed = "implemented"
closed_at = 2026-12-23
+++

Found while checking the specs against the code. Capabilities: `sites/wordpress-hosting`. The spec derives `appName` only for a second-to-last label of lowercase letters and digits, and names the database after `appName` only when it is letters, digits and underscores; the hyphenated case is left out until fixed.

`appName` accepts `-` (`nix/modules/wordpress/options.nix:128`, `[a-z_][a-z0-9_-]*`) and defaults to `wp<label>` (`options.nix:129`), but nixpkgs's mysql module emits `GRANT ... ON <db>.*` unquoted (nixpkgs `mysql.nix:752`, our `wordpress/db.nix:262`). Verified: domain `my-shop.test` gives `appName = "wpmy-shop"` and the generated `GRANT ALL PRIVILEGES ON wpmy-shop.* ...` is a SQL syntax error, so MariaDB's post-start fails.

Fix: restrict `appName` to `[a-z_][a-z0-9_]*` and map `-` to `_` in the default; add an eval test. Also assert that `appName` does not collide with another user or group (for example `nginx`, `muelle`, `muelle-backup`, `muelle-preview`): `isSystemUser` definitions merge silently (`wordpress/default.nix:211-221`), so `appName = "muelle"` would merge into the receiver's account; and the assertion messages for a clash do not name the sites (`default.nix:75`).

Related: [[053]], [[056]].

Done when: `appName` accepts only letters, digits and underscores, the default maps a hyphen to an underscore, a name that clashes with a service account or with another site is refused with a message that names the site or sites, with eval tests, and `wordpress-hosting` says so.
