# Must-use plugins managed by muelle, linked into each site's
# `wp-content/mu-plugins` by a oneshot unit, run as the site's user (at boot, every
# hour and when its options change):
# `hardening.php` (anonymous visitors cannot enumerate users), a generated one
# that sets `DISALLOW_FILE_EDIT` and `DISALLOW_FILE_MODS` (`hardening.disableFileEdit`,
# `hardening.disableFileMods`) and one that stops WordPress generating the image
# sizes in `imageSizes.disable`.
# The files live in the nix store: they cannot drift, and are put back (or
# removed, when the option is turned off) by the next run. Only emptying the
# page cache, which nginx owns, runs as root, in a step of its own.
{
  config,
  lib,
  pkgs,
  ...
}:
let
  cfg = config.services.muelle;

  hardening = ./mu-plugins/hardening.php;

  imageSizes =
    sizes:
    pkgs.writeText "muelle-image-sizes.php" ''
      <?php
      /**
       * Plugin Name: Muelle image sizes
       * Description: Stop generating image sizes the theme does not use. Managed by muelle; do not edit.
       */
      add_action('init', function () {
      	foreach ([${lib.concatMapStringsSep ", " (n: "'${n}'") sizes}] as $size) {
      		remove_image_size($size);
      	}
      }, 20);
    '';

  # a constant already defined by wp-config.php wins
  fileMods =
    s:
    pkgs.writeText "muelle-file-mods.php" ''
      <?php
      /**
       * Plugin Name: Muelle file edits
       * Description: Disable the plugin and theme editors, and installing and updating from wp-admin if asked. Managed by muelle; do not edit.
       */
      ${lib.optionalString s.hardening.disableFileEdit "if (!defined('DISALLOW_FILE_EDIT')) { define('DISALLOW_FILE_EDIT', true); }"}
      ${lib.optionalString s.hardening.disableFileMods "if (!defined('DISALLOW_FILE_MODS')) { define('DISALLOW_FILE_MODS', true); }"}
    '';

  # file name in mu-plugins -> store path, or null: not wanted, removed if ours
  wanted = s: {
    "muelle-hardening.php" = if s.hardening.hideUsers then hardening else null;
    "muelle-file-mods.php" =
      if s.hardening.disableFileEdit || s.hardening.disableFileMods then fileMods s else null;
    "muelle-image-sizes.php" =
      if s.imageSizes.disable != [ ] then imageSizes s.imageSizes.disable else null;
  };

  link = pkgs.writeShellApplication {
    name = "muelle-wp-mu-plugins";
    runtimeInputs = with pkgs; [
      coreutils
      gnugrep
    ];
    text = ''
      # runs as the site's user. From the unit's environment: ROOT; LINKS ("name
      # target" per line), REMOVE (names)
      marker=$RUNTIME_DIRECTORY/changed
      rm -f "$marker"
      [ -d "$ROOT/wp-content" ] || { echo "no $ROOT/wp-content, nothing to do"; exit 0; }
      dir=$ROOT/wp-content/mu-plugins
      [ -d "$dir" ] || install -d -m 755 "$dir"
      changed=0

      while read -r name target; do
        [ -n "$name" ] || continue
        if [ "$(readlink "$dir/$name" || true)" != "$target" ]; then
          ln -sfn "$target" "$dir/$name"
          echo "linked $name"
          changed=1
        fi
      done <<< "$LINKS"

      for name in $REMOVE; do
        if [ -L "$dir/$name" ] && readlink "$dir/$name" | grep -q '^/nix/store/'; then
          rm "$dir/$name"
          echo "removed $name"
          changed=1
        fi
      done

      # tell the purge step (the next one, as root)
      if [ "$changed" = 1 ]; then touch "$marker"; fi
    '';
  };

  # cached responses were made without (or with) the plugins: drop them. Runs
  # as root (the cache belongs to nginx) and touches only CACHE_DIR, never the
  # site's tree
  purge = pkgs.writeShellApplication {
    name = "muelle-wp-mu-plugins-purge";
    runtimeInputs = with pkgs; [
      coreutils
      findutils
    ];
    text = ''
      # from the unit's environment: CACHE_DIR
      marker=$RUNTIME_DIRECTORY/changed
      if [ -e "$marker" ]; then
        rm -f "$marker"
        if [ -d "$CACHE_DIR" ]; then
          find "$CACHE_DIR" -type f -delete
          echo "purged $CACHE_DIR"
        fi
      fi
    '';
  };

  unit =
    s:
    let
      w = wanted s;
      present = lib.filterAttrs (_: v: v != null) w;
    in
    {
      description = "mu-plugins of ${s.domain}";
      wantedBy = [ "multi-user.target" ];
      after = [ "local-fs.target" ];
      # at boot, every hour (a deleted link comes back, WordPress installed
      # after the boot is picked up) and, restarted by the switch, when a
      # plugin or an option changed
      startAt = "hourly";
      restartTriggers = lib.attrValues present ++ [ (lib.concatStringsSep "," (lib.attrNames present)) ];
      environment = {
        ROOT = s.root;
        CACHE_DIR = "/var/cache/nginx/${s.appName}";
        LINKS = lib.concatStringsSep "\n" (lib.mapAttrsToList (n: p: "${n} ${p}") present);
        REMOVE = lib.concatStringsSep " " (lib.attrNames (lib.filterAttrs (_: v: v == null) w));
      };
      serviceConfig = {
        # no RemainAfterExit: an active unit would ignore the timer's start
        Type = "oneshot";
        User = s.appName;
        Group = s.appName;
        # holds the mark "something changed" between the two steps
        RuntimeDirectory = "muelle-wp-mu-plugins-${s.appName}";
        ExecStart = lib.getExe link;
        # `+`: as root, the cache is nginx's
        ExecStartPost = lib.optional s.caching.enable "+${lib.getExe purge}";
        NoNewPrivileges = true;
        PrivateTmp = true;
      };
    };
in
{
  config = lib.mkIf cfg.enable {
    systemd.services = lib.mapAttrs' (
      _: s: lib.nameValuePair "muelle-wp-mu-plugins-${s.appName}" (unit s)
    ) cfg.wordpress.sites;
  };
}
