# services.muelle: options shared by every part of the module.
#
#   core/    site registry, user, directories, config JSON, admin CLI,
#            webhook, prune and inventory units, site helpers, CI options
#            of deployed sites
#   nginx/   the muelle domain vhost (hooks, status, listing), shared headers
#   static/  static sites (static.sites): prod, next/preview and apex vhosts
#   wordpress/ WordPress sites (wordpress.sites, experimental): vhost,
#            php-fpm pool, MariaDB database and user
#
# Each kind declares its sites under services.muelle.<kind>.sites and adds
# them to the registry; core reads only the registry.
{
  lib,
  pkgs,
  ...
}:
let
  inherit (lib) mkOption mkEnableOption types;
in
{
  imports = [
    ./core
    ./nginx
    ./static
    ./wordpress
    # v4.0.0: no aliases, evaluation fails with these messages
    (lib.mkRemovedOptionModule [ "services" "muelle" "sites" ] ''
      Sites are declared per kind since muelle 4.0.0: move them to
      services.muelle.static.sites (same options).
    '')
    (lib.mkRemovedOptionModule [ "services" "muelle" "previewVhost" ] ''
      Renamed to services.muelle.gateVhost in muelle 4.0.0 (it also gates the listing).
      The per-site services.muelle.static.sites.<name>.previewVhost keeps its name.
    '')
    (lib.mkRemovedOptionModule [ "services" "muelle" "securityHeaders" ] ''
      Deprecated since muelle 3.2.0, removed in 4.0.0: set services.muelle.headers
      (name = value; null drops one) instead.
    '')
  ];

  options.services.muelle = {
    enable = mkEnableOption "muelle deploy receiver";

    package = mkOption {
      type = types.package;
      internal = true;
      readOnly = true;
      default = pkgs.callPackage ../../package.nix { };
      description = "The muelle package run by every unit and the admin CLI.";
    };

    domain = mkOption {
      type = types.str;
      example = "muelle.example.com";
      description = ''
        Host serving `/hooks/<site>`, `/status/<id>` and the listing of
        next/preview environments at `/`. Those environments are served at
        `next-<site>.<domain>` and `<hash>-<site>.<domain>`.
      '';
    };
    acmeHost = mkOption {
      type = types.str;
      description = "ACME cert (security.acme.certs name) covering `domain` and `*.<domain>`.";
    };
    baseDir = mkOption {
      type = types.str;
      default = "/var/www/muelle";
      description = "Root of `<site>/<slot>/{releases,current}`.";
    };
    stateDir = mkOption {
      type = types.str;
      default = "/var/lib/muelle";
      description = "Status and job files, pending payloads, logs and locks.";
    };
  };
}
