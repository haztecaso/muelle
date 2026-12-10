# One php-fpm pool per WordPress site, running as the site's user. nginx
# reaches it through the `php-<appName>` upstream (vhost.nix).
{
  config,
  lib,
  ...
}:
let
  cfg = config.services.muelle;
in
{
  config = lib.mkIf cfg.enable {
    services.phpfpm = lib.mkMerge (
      lib.mapAttrsToList (_: s: {
        pools.${s.appName} = {
          user = s.appName;
          settings = {
            "listen.owner" = config.services.nginx.user;
            "pm" = "dynamic";
            "pm.max_children" = 32;
            "pm.max_requests" = 500;
            "pm.start_servers" = 2;
            "pm.min_spare_servers" = 2;
            "pm.max_spare_servers" = 5;
            "php_admin_value[error_log]" = "stderr";
            "php_admin_flag[log_errors]" = true;
            "catch_workers_output" = true;
          };
          phpOptions = {
            upload_max_filesize = "${toString s.maxUploadMB}M";
            post_max_size = "${toString s.maxUploadMB}M";
            "opcache.enable" = 1;
            "opcache.memory_consumption" = 128;
            "opcache.interned_strings_buffer" = 8;
            "opcache.max_accelerated_files" = 4000;
            "opcache.revalidate_freq" = 2;
            "opcache.fast_shutdown" = 1;
          };
          # the pool's own PHP, for WordPress code that runs `php`
          phpEnv."PATH" = lib.makeBinPath [ config.services.phpfpm.pools.${s.appName}.phpPackage ];
        };
      }) cfg.wordpress.sites
    );
  };
}
