# The site registry: one entry per site of every kind, read by core (hooks,
# credentials, directories, config JSON) and later by the CLI and the UI.
# Each kind adds its sites to `registryEntries`; `registry` is the read-only
# view keyed by site name. Site names are unique across kinds.
{
  config,
  lib,
  ...
}:
let
  inherit (lib) mkOption mkIf types;
  cfg = config.services.muelle;

  entryModule = {
    options = {
      name = mkOption {
        type = types.str;
        description = "Site name: the attribute name under `services.muelle.<kind>.sites`.";
      };
      kind = mkOption {
        type = types.str;
        example = "static";
        description = "Kind declaring the site: its options live in `services.muelle.<kind>.sites.<name>`.";
      };
      domain = mkOption {
        type = types.nullOr types.str;
        default = null;
        description = "Domain of the site's prod vhost, if muelle declares one.";
      };
      prodUrl = mkOption {
        type = types.nullOr types.str;
        default = null;
        description = "Public URL of the prod environment.";
      };
      capabilities = mkOption {
        type = types.listOf (
          types.enum [
            "deploy"
            "inventory"
            "backup"
          ]
        );
        default = [ ];
        description = ''
          What muelle does for the site. `deploy`: builds arrive from CI
          through `/hooks/<name>` (needs `ci` and `prodUrl`). `inventory`:
          `muelle inventory` reports what is deployed or installed in the
          site, read directly or, for sites with a `helper`, through it.
          `backup`: the site is backed up by `muelle-backup` (see
          `services.muelle.backups`).
        '';
      };
      helper = mkOption {
        type = types.nullOr (
          types.submodule {
            options = {
              user = mkOption {
                type = types.str;
                description = "System user the site's helper runs as.";
              };
              packages = mkOption {
                type = types.listOf types.package;
                default = [ ];
                description = "Packages on the helper's PATH (e.g. wp-cli).";
              };
              environment = mkOption {
                type = types.attrsOf types.str;
                default = { };
                description = "Extra environment of the helper.";
              };
              writePaths = mkOption {
                type = types.listOf types.str;
                default = [ ];
                description = "Paths the helper may write (`ReadWritePaths`); everything else stays read-only.";
              };
            };
          }
        );
        default = null;
        description = ''
          The site helper: actions muelle runs as the site's own user, through
          `<siteHelper.socketDir>/<name>.sock` (see `core/helper.nix`). Null
          for kinds whose files muelle owns.
        '';
      };
      settings = mkOption {
        type = types.attrs;
        default = { };
        description = ''
          The kind's own fields of the site in the config JSON, with the
          names of its Python class (snake_case). Opaque to core.
        '';
      };
      ci = mkOption {
        type = types.nullOr types.attrs;
        default = null;
        description = ''
          The site's CI options (see `core/ci.nix`): `repo`, `secretFile`,
          `envs`, `prodBranches`, `publicApex`, `previewTtlDays`. Null for
          kinds not deployed from CI.
        '';
      };
    };
  };

  entries = cfg.registryEntries;
  where = e: "services.muelle.${e.kind}.sites.${e.name}";

  # name -> entries, for the uniqueness checks
  byName = lib.groupBy (e: e.name) entries;
  byDomain = lib.groupBy (e: e.domain) (lib.filter (e: e.domain != null) entries);
  clashes = lib.filterAttrs (_: es: lib.length es > 1);
in
{
  options.services.muelle = {
    registryEntries = mkOption {
      type = types.listOf (types.submodule entryModule);
      default = [ ];
      internal = true;
      description = "Sites of every kind, one entry each. Kinds add theirs here; read `registry` instead.";
    };
    registry = mkOption {
      type = types.attrsOf (types.submodule entryModule);
      internal = true;
      readOnly = true;
      default = lib.listToAttrs (map (e: lib.nameValuePair e.name e) entries);
      defaultText = lib.literalExpression "registryEntries by name";
      description = "Sites of every kind by name: kind, domain, prod URL, capabilities and CI options.";
    };
  };

  config = mkIf cfg.enable {
    assertions = [
      {
        assertion = entries != [ ];
        message = "services.muelle: no sites declared (e.g. services.muelle.static.sites)";
      }
    ]
    ++ lib.mapAttrsToList (name: es: {
      assertion = false;
      message = "services.muelle: site ${name} is declared more than once (${
        lib.concatMapStringsSep ", " where es
      }); site names are unique across kinds";
    }) (clashes byName)
    ++ lib.mapAttrsToList (domain: es: {
      assertion = false;
      message = "services.muelle: ${lib.concatMapStringsSep ", " where es} share the domain ${domain}";
    }) (clashes byDomain)
    ++ map (e: {
      assertion = e.domain != cfg.domain;
      message = "${where e}: domain cannot be the muelle domain ${cfg.domain}, its vhost would merge with the host's";
    }) (lib.filter (e: e.domain != null) entries)
    ++ map (e: {
      # prod and next are slot names: `<slot>-<site>` would be ambiguous
      assertion =
        builtins.match "[a-z0-9][a-z0-9-]*" e.name != null && builtins.match "prod|next" e.name == null;
      message = "${where e}: name must match [a-z0-9][a-z0-9-]* and not be prod or next";
    }) entries
    ++ map (e: {
      assertion = lib.elem "deploy" e.capabilities -> e.ci != null && e.prodUrl != null;
      message = "${where e}: the deploy capability needs ci and prodUrl";
    }) entries;
  };
}
