# What muelle does to keep WordPress sites apart:
#
# - `wp-config.php` is private to the site's user (a unit per site), for every
#   site;
# - with `hardening.isolation.enable` (the default), the site's php-fpm unit
#   cannot see the roots of the other sites.
#
# The PHP side (`open_basedir`, `disable_functions`, the socket) is in php.nix;
# the must-use plugins (`hardening.hideUsers`) in mu-plugins.nix.
{
  config,
  lib,
  pkgs,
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

  wpConfig = pkgs.writeShellApplication {
    name = "muelle-wp-config";
    runtimeInputs = [ pkgs.coreutils ];
    text = ''
      # from the unit's environment: FILE (wp-config.php), OWNER (the user it runs as)
      if [ ! -e "$FILE" ] && [ ! -L "$FILE" ]; then
        echo "no $FILE, nothing to do"
        exit 0
      fi
      if [ -L "$FILE" ]; then
        echo "$FILE is a symlink: not touched" >&2
        exit 1
      fi
      chmod 0600 "$FILE"
      if [ "$(stat -c '%a %U' "$FILE")" != "600 $OWNER" ]; then
        echo "$FILE is not 0600 and owned by $OWNER" >&2
        exit 1
      fi
      echo "$FILE: 0600"
    '';
  };
in
{
  config = lib.mkIf cfg.enable {
    # wp-config.php holds the keys and salts (and a password, if the site has
    # one): only the site's user reads it. The unit runs as that user, which
    # can always chmod its own file: unlike tmpfiles, it does not depend on who
    # owns the directories above `root` (tmpfiles refuses to cross from one
    # owner to another). It fails, visibly, when the file is not the site's
    # user's or is a symlink.
    systemd.services = lib.mkMerge (
      lib.mapAttrsToList (
        _: s:
        lib.mkMerge [
          {
            "muelle-wp-config-${s.appName}" = {
              description = "wp-config.php of ${s.domain}";
              wantedBy = [ "multi-user.target" ];
              after = [ "local-fs.target" ];
              # at boot, when the unit changes, and daily: a plugin or a
              # restore that loosens the mode is corrected
              startAt = "daily";
              environment = {
                FILE = "${s.root}/wp-config.php";
                OWNER = s.appName;
              };
              serviceConfig = {
                Type = "oneshot";
                User = s.appName;
                Group = s.appName;
                ExecStart = lib.getExe wpConfig;
                NoNewPrivileges = true;
                PrivateTmp = true;
              };
            };
          }
          # `-`: a root that does not exist (yet) is not an error
          (lib.mkIf s.hardening.isolation.enable {
            "phpfpm-${s.appName}".serviceConfig.InaccessiblePaths = map (r: "-${r}") (othersRoots s);
          })
        ]
      ) sites
    );
  };
}
