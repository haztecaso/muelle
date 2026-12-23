# Options of `services.muelle.wordpress`: the per-site submodule
# (`sites.<name>`) and the settings every site shares (`backup`,
# `registerMysqlBackup`). What they configure is in the other files of this
# directory: vhost.nix, php.nix, db.nix, hardening.nix and mu-plugins.nix.
{
  config,
  lib,
  ...
}:
let
  inherit (lib) mkOption types;
  cfg = config.services.muelle;

  siteModule =
    { config, ... }:
    let
      labels = lib.splitString "." config.domain;
      # second-to-last label of the domain: `example` in `www.example.com`
      basename = lib.elemAt labels (lib.length labels - 2);
    in
    {
      options = {
        domain = mkOption {
          type = types.strMatching "[^.]+(\\.[^.]+)+";
          example = "blog.example.com";
          description = "Domain of the site: muelle declares its nginx vhost (HTTPS only).";
        };
        acmeHost = mkOption {
          type = types.str;
          default = config.domain;
          defaultText = lib.literalExpression "domain";
          description = "ACME cert (security.acme.certs name) of the vhost.";
        };
        appName = mkOption {
          type = types.strMatching "[a-z_][a-z0-9_]*";
          default = "wp${lib.replaceStrings [ "-" ] [ "_" ] basename}";
          defaultText = lib.literalExpression ''"wp<second-to-last label of domain>"'';
          example = "wpblog";
          description = ''
            Name of the system user running the site's php-fpm pool, of its
            group, of the pool itself (`phpfpm-<appName>.service`) and of its
            MariaDB database and user. Letters, digits and underscores:
            the database name is not quoted in the grants, and a hyphen in
            the default is mapped to an underscore.
          '';
        };
        root = mkOption {
          type = types.str;
          default = "/var/www/wordpress/${config.domain}";
          defaultText = lib.literalExpression ''"/var/www/wordpress/''${domain}"'';
          description = ''
            WordPress installation served by the vhost, the home of the site
            user. muelle does not create it.
          '';
        };
        logFilePrefix = mkOption {
          type = types.str;
          default = config.appName;
          defaultText = lib.literalExpression "appName";
          description = "nginx logs go to `/var/log/nginx/<logFilePrefix>-{error,access}.log`.";
        };
        errorLogFile = mkOption {
          type = types.str;
          readOnly = true;
          default = "/var/log/nginx/${config.logFilePrefix}-error.log";
          defaultText = lib.literalExpression ''"/var/log/nginx/''${logFilePrefix}-error.log"'';
          description = "Error log path.";
        };
        accessLogFile = mkOption {
          type = types.str;
          readOnly = true;
          default = "/var/log/nginx/${config.logFilePrefix}-access.log";
          defaultText = lib.literalExpression ''"/var/log/nginx/''${logFilePrefix}-access.log"'';
          description = "Access log path.";
        };
        maxUploadMB = mkOption {
          type = types.ints.positive;
          default = 50;
          description = "Largest upload in MB, for nginx (`client_max_body_size`) and PHP.";
        };
        caching = {
          enable = lib.mkEnableOption "nginx FastCGI page caching, purged through `/purge/<path>` and `/purgeall` from the host itself";
          time = mkOption {
            type = types.str;
            default = "30d";
            example = "60m";
            description = "How long cached 200 (and 301/302) responses stay valid, in nginx time units (s, m, h, d).";
          };
          excludeRedirects = mkOption {
            type = types.bool;
            default = false;
            description = "Do not cache 301 and 302 responses.";
          };
        };
        headers = mkOption {
          type = types.attrsOf (types.nullOr types.str);
          default = { };
          example = {
            X-Content-Type-Options = "nosniff";
          };
          description = ''
            Response headers of the site's vhost, as `name = value`. Unlike
            other vhosts muelle declares, WordPress vhosts do not send
            `services.muelle.headers`: their defaults (`X-Frame-Options:
            DENY`) break wp-admin, which frames the site.
          '';
        };
        imageSizes.disable = mkOption {
          type = types.listOf (types.strMatching "[A-Za-z0-9_-]+");
          default = [ ];
          example = [
            "1536x1536"
            "2048x2048"
          ];
          description = ''
            Image sizes WordPress should stop generating (names as registered,
            e.g. the `1536x1536` and `2048x2048` that core adds and many
            themes never use). Existing thumbnails are not touched. Done by a
            generated must-use plugin.
          '';
        };
        hardening = {
          hideUsers = mkOption {
            type = types.bool;
            default = true;
            description = ''
              Hide users from anonymous visitors: `/wp-json/wp/v2/users`,
              `?rest_route=/wp/v2/users`, `?author=N` (which redirects to
              `/author/<login>/`) and the core sitemap of authors. Logged-in
              users are not affected. Done by a must-use plugin muelle links
              into `wp-content/mu-plugins`; changing the option purges the
              site's page cache, which would otherwise keep serving the
              old responses.
            '';
          };
          disableFileEdit = mkOption {
            type = types.bool;
            default = true;
            description = ''
              Remove the plugin and theme editors from wp-admin
              (`DISALLOW_FILE_EDIT`), so a stolen admin session cannot paste
              PHP into a plugin. Installing a plugin from wp-admin still
              works: see `disableFileMods`. Done by a must-use plugin muelle
              links into `wp-content/mu-plugins`; a `wp-config.php` that
              defines the constant itself wins over it.
            '';
          };
          # TODO: turn this on by default for the sites whose updates muelle
          # manages (wp-cli, with backups and checks), once those exist: see
          # "WordPress automatic updates with staging and rollback" (#64). Until
          # then it would leave a site without updates, so it is off.
          disableFileMods = mkOption {
            type = types.bool;
            default = false;
            description = ''
              Forbid installing, updating and deleting plugins, themes and
              core from wp-admin (`DISALLOW_FILE_MODS`, which includes
              `disableFileEdit`), and WordPress's own automatic updates. A
              stolen admin session can no longer add code, but **nobody
              updates the site unless you do** (`wp plugin update`, as the
              site's user): wp-cli is not affected by the constant. Premium
              plugins and themes that update through their own license
              cannot be updated from wp-admin either. Same mechanism as
              `disableFileEdit`.
            '';
          };
          isolation = {
            enable = mkOption {
              type = types.bool;
              default = true;
              description = ''
                Confine the site's php-fpm pool to the site: PHP may only
                access `root`, `/tmp` and `/nix/store` (`open_basedir`) and the
                pool's unit cannot see the other sites' roots. Turn it off for
                a site whose plugins need to reach elsewhere on the host.
              '';
            };
            openBasedir = mkOption {
              type = types.listOf types.str;
              default = [ ];
              example = [ "/var/lib/shared-fonts" ];
              description = "Further paths PHP may access, added to `open_basedir`.";
            };
            disableFunctions = mkOption {
              type = types.listOf types.str;
              default = [ ];
              example = [
                "exec"
                "passthru"
                "proc_open"
                "shell_exec"
                "system"
              ];
              description = ''
                PHP functions to disable in the pool (`disable_functions`).
                Empty by default: some plugins run programs. Disabling the
                ones above is a good hardening for a site that does not need them.
              '';
            };
          };
        };
        backup = {
          enable = mkOption {
            type = types.bool;
            default = true;
            description = "Back the site up when `services.muelle.backups.destinations` is set.";
          };
          maintenanceMode = mkOption {
            type = types.enum [
              "off"
              "dump"
              "full"
            ];
            default = cfg.wordpress.backup.maintenanceMode;
            defaultText = lib.literalExpression "services.muelle.wordpress.backup.maintenanceMode";
            description = "See `services.muelle.wordpress.backup.maintenanceMode`.";
          };
          excludes = mkOption {
            type = types.listOf types.str;
            default = [ ];
            description = "Paths relative to `root` whose contents are left out, added to the kind's.";
          };
        };
      };
    };
in
{
  options.services.muelle.wordpress.sites = mkOption {
    type = types.attrsOf (types.submodule siteModule);
    default = { };
    description = ''
      WordPress sites. **Experimental**: these options may change in minor
      releases until the stack they run on (nginx, php-fpm, MariaDB) is split
      into reusable components. See the [Upgrade notes](../guides/upgrading.md).
    '';
  };

  options.services.muelle.wordpress.backup = {
    maintenanceMode = mkOption {
      type = types.enum [
        "off"
        "dump"
        "full"
      ];
      default = "dump";
      description = ''
        WordPress maintenance mode during a backup. `off`: never. `dump`: while
        the database is dumped (seconds). `full`: until the files are archived
        too, so database and files are consistent with each other. A site
        already in maintenance mode is left as it is.
      '';
    };
    defaultExcludes = mkOption {
      type = types.listOf types.str;
      default = [
        "wp-content/cache"
        "wp-content/et-cache"
        "wp-content/uploads-webpc"
        "wp-content/smush-webp"
        "wp-content/languages/mo-cache"
        "wp-content/upgrade"
        "wp-content/upgrade-temp-backup"
        "wp-content/updraft"
        "wp-content/ai1wm-backups"
        "wp-content/backups-dup-pro"
      ];
      description = ''
        Paths relative to `root` whose contents are not archived (the
        directories are, empty): regenerable caches and other backup
        plugins' archives. Replace the list to drop one. After a restore,
        image conversion copies (`uploads-webpc`) must be regenerated.
      '';
    };
    excludes = mkOption {
      type = types.listOf types.str;
      default = [ ];
      description = "Further paths for every site, added to `defaultExcludes`.";
    };
  };

  options.services.muelle.wordpress.registerMysqlBackup = mkOption {
    type = types.bool;
    default = true;
    description = ''
      **Deprecated**, removed in muelle 5. Add each site's database to
      `services.mysqlBackup.databases`. Superseded by `services.muelle.backups`:
      set it to `false` once the host's own backups no longer need it.
    '';
  };
}
