# One php-fpm pool per WordPress site, running as the site's user. nginx
# reaches it through the `php-<appName>` upstream (vhost.nix).
#
# Isolation between sites (`isolation`, on by default): PHP may only touch the
# site's own root (`open_basedir`), and the pool's unit does not see the other
# sites' roots, so code running in one pool (a vulnerable plugin) cannot read
# or change another site's files, even by running a program.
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
          // lib.optionalAttrs s.isolation.enable {
            # /nix/store: PHP's own files; /tmp: uploads (private to the unit)
            "php_admin_value[open_basedir]" = lib.concatStringsSep ":" (
              [
                s.root
                "/tmp"
                "/nix/store"
                "/dev/urandom"
              ]
              ++ s.isolation.openBasedir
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
          // lib.optionalAttrs (s.isolation.enable && s.isolation.disableFunctions != [ ]) {
            disable_functions = lib.concatStringsSep "," s.isolation.disableFunctions;
          };
          # the pool's own PHP, for WordPress code that runs `php`
          phpEnv."PATH" = lib.makeBinPath [ config.services.phpfpm.pools.${s.appName}.phpPackage ];
        };
      }) sites
    );

    # `-`: a root that does not exist (yet) is not an error
    systemd.services = lib.mkMerge (
      lib.mapAttrsToList (
        _: s:
        lib.mkIf s.isolation.enable {
          "phpfpm-${s.appName}".serviceConfig.InaccessiblePaths = map (r: "-${r}") (othersRoots s);
        }
      ) sites
    );
  };
}
