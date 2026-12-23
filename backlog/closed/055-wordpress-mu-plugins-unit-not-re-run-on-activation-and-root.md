+++
title = "WordPress mu-plugins unit: not re-run on activation, and root in a tree the site controls"
type = "bug"
origin = "explore"
created = 2026-12-17
labels = []
prs = []
closed = "implemented"
closed_at = 2026-12-23
+++

Found while checking the specs against the code. Capability: `sites/wordpress-hardening` (managed must-use plugins). The spec says the plugins are linked "when the host boots, when the options change and when its unit is restarted"; docs and comments claim "on every activation".

- **Not re-run on every activation**: the unit is `Type=oneshot` with `RemainAfterExit` and `restartTriggers` (`nix/modules/wordpress/mu-plugins.nix:472-496`), so a switch re-runs it only when its options changed. A deleted link is not restored, and WordPress installed after activation is not picked up until reboot or a manual restart (the VM test restarts it by hand, `tests/vm.nix:366`). The same wording is in `docs/src/guides/wordpress.md:82`, `docs/src/reference/host-contract.md:59` and the header comment of `mu-plugins.nix`. Either add `startAt = "hourly"` or a `.path` unit on `wp-content`, or correct the docs. Related to [[018]] (automatic WordPress init on activation).
- **Root in a tree the site user controls** (`mu-plugins.nix:439-469`, `491-495`): `install -d`, `ln -sfn`, `rm` and `find -delete` follow a `mu-plugins` or `wp-content` symlink planted by the site user (confused deputy, fixed file names but arbitrary directories). The wp-config unit already avoids this by running as the site user. Run the link step as `User = appName` (with `ExecStartPost=+` only for the cache purge on `/var/cache/nginx/<appName>`), or refuse symlinked `wp-content` and `mu-plugins`.
- `muelle-wp-mu-plugins` runs as root and there is no option to disable the wp-config unit (it exists for every site).

Not promised by the specs until fixed or decided: the on-every-activation promise and the privilege level. Related: [[018]], [[043]].
