# Global deploy options, user and directories. Sites are declared by each
# kind (static/, ...) and reach core through the registry.
{
  config,
  lib,
  ...
}:
let
  inherit (lib) mkOption mkIf types;
  cfg = config.services.muelle;
  deployable = lib.filterAttrs (_: e: lib.elem "deploy" e.capabilities) cfg.registry;
in
{
  imports = [
    ./registry.nix
    ./helper.nix
    ./backups.nix
    ./executors.nix
    ./previews.nix
    ./settings.nix
    ./units.nix
  ];

  options.services.muelle = {
    port = mkOption {
      type = types.port;
      default = 9077;
      description = "Local port of the webhook daemon.";
    };
    maxSkew = mkOption {
      type = types.int;
      default = 300;
      description = "Seconds a request timestamp may differ from the server clock.";
    };
    keepReleases = mkOption {
      type = types.ints.positive;
      default = 3;
      description = "Releases kept per slot.";
    };
    keepPreviews = mkOption {
      type = types.ints.positive;
      default = 10;
      description = "Preview slots kept per site (oldest removed first).";
    };
    previewTtlDays = mkOption {
      type = types.nullOr types.ints.positive;
      default = 30;
      description = ''
        Days after its last deploy a preview is removed (daily, by `muelle-prune.timer`).
        Null disables expiry. Overridable per site.
      '';
    };
    maxArtifactBytes = mkOption {
      type = types.ints.positive;
      default = 200 * 1024 * 1024;
      description = "Maximum artifact download size.";
    };
    maxExtractedBytes = mkOption {
      type = types.ints.positive;
      default = 2 * 1024 * 1024 * 1024;
      description = "Maximum total uncompressed size of an artifact (guards against zip bombs).";
    };
    maxArtifactFiles = mkOption {
      type = types.ints.positive;
      default = 50000;
      description = "Maximum number of entries (files and directories) in an artifact.";
    };
    artifactUrlBase = mkOption {
      type = types.str;
      default = "https://api.github.com/repos";
      description = "Artifacts must be fetched from `<artifactUrlBase>/<repo>/`.";
    };
  };

  # an executor host (`agent.enable`) needs the user and the state directories, not the rest
  config = mkIf (cfg.enable || cfg.agent.enable) {
    users.users.muelle = {
      isSystemUser = true;
      group = "muelle";
      description = "muelle deploy receiver";
      # reaches the site helper sockets
      extraGroups = [ "muelle-site" ];
    };
    users.groups.muelle = { };
    # the authorization of the site helper sockets: muelle and the backup user, nobody else
    users.groups.muelle-site = { };

    systemd.tmpfiles.rules = [
      "d ${cfg.stateDir} 0755 muelle muelle -"
      "d ${cfg.stateDir}/status 0755 muelle muelle 30d"
      "d ${cfg.stateDir}/pending 0700 muelle muelle 1d"
      "d ${cfg.stateDir}/log 0750 muelle muelle 30d"
      "d ${cfg.stateDir}/jobs 0750 muelle muelle 30d"
      "d ${cfg.stateDir}/locks 0750 muelle muelle -"
      "d ${cfg.stateDir}/index 0755 muelle muelle -"
      "d ${cfg.stateDir}/inventory 0750 muelle muelle -"
    ]
    ++ lib.optionals cfg.enable (
      [ "d ${cfg.baseDir} 0755 muelle muelle -" ]
      ++ lib.mapAttrsToList (name: _: "d ${cfg.baseDir}/${name} 0755 muelle muelle -") deployable
    );
  };
}
