# A MariaDB database and user per WordPress site, both named `appName`. The
# user authenticates through the unix socket as the site's system user, so
# there is no password. The database is added to `services.mysqlBackup`,
# which the host enables and configures (deprecated: `registerMysqlBackup`).
{
  config,
  lib,
  ...
}:
let
  cfg = config.services.muelle;
  sites = cfg.wordpress.sites;
in
{
  config = lib.mkIf cfg.enable {
    services.mysql = lib.mkMerge (
      lib.mapAttrsToList (_: s: {
        enable = true;
        ensureDatabases = [ s.appName ];
        ensureUsers = [
          {
            name = s.appName;
            ensurePermissions = {
              "${s.appName}.*" = "ALL PRIVILEGES";
            };
          }
        ];
      }) sites
    );

    services.mysqlBackup = lib.mkIf cfg.wordpress.registerMysqlBackup (
      lib.mkMerge (lib.mapAttrsToList (_: s: { databases = [ s.appName ]; }) sites)
    );

    warnings =
      lib.optional
        (cfg.wordpress.registerMysqlBackup && sites != { } && config.services.mysqlBackup.enable)
        ''
          services.muelle.wordpress.registerMysqlBackup is deprecated and will be removed in muelle 5:
          muelle now backs its sites up itself (services.muelle.backups). Once you rely on those
          backups, set registerMysqlBackup = false. See the upgrade notes.
        '';
  };
}
