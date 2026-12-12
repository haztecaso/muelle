# What muelle does to keep WordPress sites apart:
#
# - `wp-config.php` is private to the site's user (tmpfiles), for every site;
# - with `hardening.isolation.enable` (the default), the site's php-fpm unit
#   cannot see the roots of the other sites.
#
# The PHP side (`open_basedir`, `disable_functions`, the socket) is in php.nix;
# the must-use plugins (`hardening.hideUsers`) in mu-plugins.nix.
{
  config,
  lib,
  ...
}:
let
  cfg = config.services.muelle;
  sites = cfg.wordpress.sites;

  # roots of the other sites, but not those that contain or are inside this
  # one: hiding them would hide part of the site itself
  othersRoots =
    s:
    lib.filter (r: r != s.root && !(lib.hasPrefix "${r}/" s.root) && !(lib.hasPrefix "${s.root}/" r)) (
      lib.mapAttrsToList (_: o: o.root) sites
    );
in
{
  config = lib.mkIf cfg.enable {
    # wp-config.php holds the keys and salts (and a password, if the site has
    # one): only the site's user reads it. `z` only adjusts what exists, as
    # muelle does not create the installation. It is applied on every switch,
    # so a plugin or a restore that loosens it is corrected.
    systemd.tmpfiles.rules = lib.mapAttrsToList (
      _: s: "z ${s.root}/wp-config.php 0600 ${s.appName} ${s.appName} -"
    ) sites;

    # `-`: a root that does not exist (yet) is not an error
    systemd.services = lib.mkMerge (
      lib.mapAttrsToList (
        _: s:
        lib.mkIf s.hardening.isolation.enable {
          "phpfpm-${s.appName}".serviceConfig.InaccessiblePaths = map (r: "-${r}") (othersRoots s);
        }
      ) sites
    );
  };
}
