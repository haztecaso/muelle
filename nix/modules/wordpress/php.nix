# One php-fpm pool per WordPress site, running as the site's user. nginx
# reaches it through the `php-<appName>` upstream (vhost.nix).
#
# Isolation between sites (`hardening.isolation`, on by default): PHP may only
# touch the site's own root (`open_basedir`), so code running in one pool (a
# vulnerable plugin) cannot read or change another site's files. The pool's
# unit not seeing the other roots, which covers programs PHP runs, is in
# hardening.nix.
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
    services.phpfpm = lib.mkMerge (
      lib.mapAttrsToList (_: s: {
        pools.${s.appName} = {
          user = s.appName;
          settings = {
            # the socket is for nginx only
            "listen.owner" = config.services.nginx.user;
            "listen.group" = config.services.nginx.group;
            "listen.mode" = "0660";
            "pm" = "dynamic";
            "pm.max_children" = 32;
            "pm.max_requests" = 500;
            "pm.start_servers" = 2;
            "pm.min_spare_servers" = 2;
            "pm.max_spare_servers" = 5;
            "php_admin_value[error_log]" = "stderr";
            "php_admin_flag[log_errors]" = true;
            "catch_workers_output" = true;
          }
          // lib.optionalAttrs s.hardening.isolation.enable {
            # /nix/store: PHP's own files; /tmp: uploads (private to the unit)
            "php_admin_value[open_basedir]" = lib.concatStringsSep ":" (
              [
                s.root
                "/tmp"
                "/nix/store"
                "/dev/urandom"
              ]
              ++ s.hardening.isolation.openBasedir
            );
          };
          phpOptions = {
            upload_max_filesize = "${toString s.maxUploadMB}M";
            post_max_size = "${toString s.maxUploadMB}M";
            # `/uploads/image.jpg/x.php` must not run image.jpg as PHP
            "cgi.fix_pathinfo" = 0;
            "opcache.enable" = 1;
            "opcache.memory_consumption" = 128;
            "opcache.interned_strings_buffer" = 8;
            "opcache.max_accelerated_files" = 4000;
            "opcache.revalidate_freq" = 2;
            "opcache.fast_shutdown" = 1;
          }
          //
            lib.optionalAttrs (s.hardening.isolation.enable && s.hardening.isolation.disableFunctions != [ ])
              {
                disable_functions = lib.concatStringsSep "," s.hardening.isolation.disableFunctions;
              };
          # the pool's own PHP, for WordPress code that runs `php`
          phpEnv."PATH" = lib.makeBinPath [ config.services.phpfpm.pools.${s.appName}.phpPackage ];
        };
      }) sites
    );

    # nixpkgs runs pools with UMask=0007: what PHP creates (a plugin's image
    # conversions, a cache) is 0660 and nginx, not in the site's group, gets
    # 403 serving it. 0022 keeps new files world-readable, as WordPress expects
    systemd.services = lib.mapAttrs' (
      _: s: lib.nameValuePair "phpfpm-${s.appName}" { serviceConfig.UMask = lib.mkForce "0022"; }
    ) sites;
  };
}
