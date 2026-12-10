# A MariaDB database and user per WordPress site, both named `appName`. The
# user authenticates through the unix socket as the site's system user, so
# there is no password. The database is added to `services.mysqlBackup`,
# which the host enables and configures.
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

    services.mysqlBackup = lib.mkMerge (
      lib.mapAttrsToList (_: s: { databases = [ s.appName ]; }) sites
    );
  };
}
