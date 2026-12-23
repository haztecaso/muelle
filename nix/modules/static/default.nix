# Static sites (`services.muelle.static.sites`): deployed from CI, served from
# `<baseDir>/<site>/<slot>/current`. Per-site options are the CI options of
# core/ci.nix plus the serving options below; the vhosts are in vhosts.nix.
{
  config,
  lib,
  ...
}:
let
  inherit (lib) mkOption mkIf types;
  cfg = config.services.muelle;
  sites = cfg.static.sites;

  siteModule =
    { name, config, ... }:
    {
      imports = [ (import ../core/ci.nix { inherit lib cfg; }) ];

      options = {
        domain = mkOption {
          type = types.nullOr types.str;
          default = null;
          example = "example.com";
          description = ''
            Domain of the prod environment. When set, muelle declares its nginx vhost:
            HTTPS only, rooted at `root`, `try_files` like next/preview, logs in
            `/var/log/nginx/<site>-{error,access}.log`. Extend it through
            `services.nginx.virtualHosts.<domain>` (e.g. extra locations).
          '';
        };
        acmeHost = mkOption {
          type = types.nullOr types.str;
          default = config.domain;
          defaultText = lib.literalExpression "domain";
          description = "ACME cert (security.acme.certs name) of the prod vhost.";
        };
        extraConfig = mkOption {
          type = types.lines;
          default = "";
          description = "Extra nginx config for the prod vhost's server block.";
        };
        previewApex = mkOption {
          type = types.nullOr types.str;
          default = null;
          example = "example.com";
          description = ''
            Apex domain whose `next.<apex>` and `<hash>.<apex>` subdomains expose this
            site's next/preview slots: a 302 to `<slot>-<site>.<domain>`, or the slot
            itself with `publicPreviews`. Needs an ACME cert of the same name covering `*.<apex>`.
          '';
        };
        publicPreviews = mkOption {
          type = types.bool;
          default = false;
          description = ''
            Serve next/previews on `previewApex` without the gate (`gateVhost`,
            `previewVhost`) and
            report their URLs there. Their content then shares a site with prod: see
            [Gating previews](../guides/previews.md). `<slot>-<site>.<domain>` stays as it is.
          '';
        };
        headers = mkOption {
          type = types.attrsOf (types.nullOr types.str);
          default = { };
          example = {
            X-Frame-Options = null;
            Content-Security-Policy = "frame-ancestors https://partner.example";
          };
          description = ''
            Response headers of this site's prod, next/preview and apex vhosts,
            merged header by header over `services.muelle.headers`; `null` drops one.
          '';
        };
        # removed in 4.0.0: declared only to fail with a pointer to `headers`
        securityHeaders = mkOption {
          type = types.unspecified;
          default = null;
          visible = false;
        };
        immutablePaths = mkOption {
          type = types.listOf (types.strMatching "/.*");
          default = [ ];
          example = [ "/_astro/" ];
          description = ''
            URL path prefixes whose files never change, because their names
            carry a content hash (e.g. Astro's `/_astro/`, Vite's `/assets/`).
            They are sent with `Cache-Control: public, max-age=31536000,
            immutable` on prod, next and previews, so browsers keep them a
            year without revalidating. Never list paths whose files change in
            place: browsers would keep stale copies.
          '';
        };
        previewVhost = mkOption {
          type = types.deferredModule;
          default = { };
          example = lib.literalExpression "{ basicAuthFile = \"/run/secrets/htpasswd\"; }";
          description = ''
            A `services.nginx.virtualHosts.<name>` module merged into this
            site's next/preview vhost, after `services.muelle.gateVhost`.
          '';
        };
        publicPreviewVhost = mkOption {
          type = types.deferredModule;
          default = { };
          example = lib.literalExpression ''{ extraConfig = "error_page 404 /404.html;"; }'';
          description = ''
            A `services.nginx.virtualHosts.<name>` module merged into this
            site's public next/preview vhost on `previewApex` (only with
            `publicPreviews`). Neither `gateVhost` nor `previewVhost` is merged there, so
            this is the place for the site's own settings, such as error pages.
          '';
        };
        root = mkOption {
          type = types.str;
          readOnly = true;
          default = "${cfg.baseDir}/${name}/prod/current";
          defaultText = lib.literalExpression ''"''${baseDir}/<name>/prod/current"'';
          description = "Document root of the prod environment (a symlink flipped on deploy). Use it in your own vhost if `domain` is unset.";
        };
      };
      config = {
        prodUrl = mkIf (config.domain != null) (lib.mkDefault "https://${config.domain}");
        publicApex = mkIf config.publicPreviews config.previewApex;
      };
    };
in
{
  imports = [ ./vhosts.nix ];

  options.services.muelle = {
    accessLogFormat = mkOption {
      type = types.nullOr types.str;
      default = null;
      example = "withHost";
      description = "nginx `log_format` name for prod vhost access logs (must be defined elsewhere). Null uses nginx's default.";
    };
    static.sites = mkOption {
      type = types.attrsOf (types.submodule siteModule);
      default = { };
      description = "Static sites, deployed from CI.";
    };
  };

  config = mkIf cfg.enable {
    services.muelle.registryEntries = lib.mapAttrsToList (name: s: {
      inherit name;
      kind = "static";
      inherit (s) domain prodUrl;
      capabilities = [
        "deploy"
        "inventory"
      ];
      ci = {
        inherit (s)
          repo
          secretFile
          envs
          prodBranches
          publicApex
          previewTtlDays
          ;
      };
    }) sites;

    # domains are checked across kinds by the registry
    assertions = [
      {
        assertion = lib.allUnique (
          lib.filter (d: d != null) (lib.mapAttrsToList (_: s: s.previewApex) sites)
        );
        message = "services.muelle.static.sites: two sites share the same previewApex";
      }
    ]
    ++ lib.mapAttrsToList (name: s: {
      assertion = s.publicPreviews -> s.previewApex != null;
      message = "services.muelle.static.sites.${name}: publicPreviews needs previewApex";
    }) sites
    ++ lib.mapAttrsToList (name: s: {
      # forceSSL without a certificate would break the vhost
      assertion = s.domain != null -> s.acmeHost != null;
      message = "services.muelle.static.sites.${name}: acmeHost cannot be null when domain is set (the vhost is HTTPS only)";
    }) sites
    ++ lib.mapAttrsToList (name: s: {
      # the apex of the previews would take over the host's own vhost
      assertion = s.previewApex != cfg.domain;
      message = "services.muelle.static.sites.${name}: previewApex cannot be the muelle domain ${cfg.domain}";
    }) sites
    ++ lib.mapAttrsToList (name: s: {
      assertion = s.securityHeaders == null;
      message = "services.muelle.static.sites.${name}.securityHeaders was removed in muelle 4.0.0: set services.muelle.static.sites.${name}.headers (name = value; null drops one) instead";
    }) sites;
  };
}
