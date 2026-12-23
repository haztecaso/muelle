# WordPress sites (`services.muelle.wordpress.sites`), experimental: an nginx
# vhost (vhost.nix), a php-fpm pool (php.nix) and a MariaDB database and user
# (db.nix) per site, plus the system user running the pool. Sites are not
# deployed from CI: muelle declares where they run, WordPress itself lives in
# `root` and is managed from wp-admin or wp-cli. The options are in options.nix;
# hardening.nix and mu-plugins.nix protect the sites from each other and from
# anonymous visitors.
{
  config,
  lib,
  pkgs,
  ...
}:
let
  inherit (lib) mkIf;
  cfg = config.services.muelle;
  sites = cfg.wordpress.sites;
  # accounts the host or muelle declare themselves, that an appName could reach
  reservedAccounts = [
    "root"
    "nobody"
    "nginx"
    "mysql"
    "muelle"
  ];
  # appName -> the names of the sites that use it
  appNames = lib.mapAttrs (_: lib.map (e: e.name)) (
    lib.groupBy (e: e.appName) (
      lib.mapAttrsToList (name: s: {
        inherit name;
        inherit (s) appName;
      }) sites
    )
  );
  backupOn = s: cfg.backups.destinations != { } && s.backup.enable;
in
{
  imports = [
    ./options.nix
    ./vhost.nix
    ./php.nix
    ./db.nix
    ./hardening.nix
    ./mu-plugins.nix
  ];

  config = mkIf cfg.enable {
    services.muelle.registryEntries = lib.mapAttrsToList (name: s: {
      inherit name;
      kind = "wordpress";
      inherit (s) domain;
      prodUrl = "https://${s.domain}";
      capabilities = [ "inventory" ] ++ lib.optional (backupOn s) "backup";
      helper = {
        user = s.appName;
        packages = [
          pkgs.wp-cli
        ]
        ++ lib.optionals (backupOn s) [
          config.services.mysql.package
          # wp-cli finds out whether the server is MariaDB with `which`; without it
          # it falls back to the deprecated `mysqldump` name
          pkgs.which
        ];
        writePaths = lib.optionals (backupOn s) [
          s.root
          "${cfg.backups.dumpDir}/${name}"
        ];
        # wp-cli caches downloads under HOME, which is root: keep it in the private /tmp
        environment.WP_CLI_CACHE_DIR = "/tmp/wp-cli-cache";
      };
      settings = {
        root = s.root;
        app_name = s.appName;
        backup =
          if backupOn s then
            {
              maintenance_mode = s.backup.maintenanceMode;
              excludes = lib.unique (
                cfg.wordpress.backup.defaultExcludes ++ cfg.wordpress.backup.excludes ++ s.backup.excludes
              );
              dump_dir = "${cfg.backups.dumpDir}/${name}";
            }
          else
            null;
      };
    }) sites;

    assertions = [
    ]
    ++ lib.mapAttrsToList (appName: names: {
      assertion = false;
      message = "services.muelle.wordpress.sites: ${lib.concatStringsSep ", " names} share the appName ${appName}";
    }) (lib.filterAttrs (_: names: lib.length names > 1) appNames)
    ++ lib.mapAttrsToList (name: s: {
      # their users and groups would merge silently into the account of the service
      assertion = !(lib.elem s.appName reservedAccounts);
      message = "services.muelle.wordpress.sites.${name}: appName ${s.appName} is the account of a service (${lib.concatStringsSep ", " reservedAccounts}); choose another";
    }) sites;

    users = lib.mkMerge (
      lib.mapAttrsToList (_: s: {
        users.${s.appName} = {
          isSystemUser = true;
          # not createHome: it would change the permissions of root
          home = s.root;
          group = s.appName;
        };
        groups.${s.appName} = { };
      }) sites
    );

    environment.systemPackages = mkIf (sites != { }) [ pkgs.wp-cli ];
  };
}
