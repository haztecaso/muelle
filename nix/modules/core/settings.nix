# The config JSON read by the Python side (MUELLE_CONFIG) and the admin CLI
# wrapping it.
{
  config,
  lib,
  pkgs,
  ...
}:
let
  inherit (lib) mkOption mkIf types;
  cfg = config.services.muelle;

  # admin CLI: runs as muelle (like the worker) with the module's config
  cli = pkgs.writeShellScriptBin "muelle" ''
    export MUELLE_CONFIG=${cfg.configFile}
    umask 0022
    cmd=(${cfg.package}/bin/muelle "$@")
    case "$(id -un)" in
      muelle) exec "''${cmd[@]}" ;;
      root) exec ${pkgs.util-linux}/bin/runuser -u muelle -- "''${cmd[@]}" ;;
      # sudo resets the environment: run this wrapper again as muelle
      *) exec sudo -u muelle "$0" "$@" ;;
    esac
  '';
in
{
  options.services.muelle = {
    settings = mkOption {
      type = types.attrs;
      internal = true;
      readOnly = true;
      # keys are the fields of muelle.config.Config and Site (checked by checks.config-parity)
      default = {
        domain = if cfg.enable then cfg.domain else "";
        base_dir = cfg.baseDir;
        state_dir = cfg.stateDir;
        max_skew = cfg.maxSkew;
        keep_releases = cfg.keepReleases;
        keep_previews = cfg.keepPreviews;
        max_artifact_bytes = cfg.maxArtifactBytes;
        max_extracted_bytes = cfg.maxExtractedBytes;
        max_artifact_files = cfg.maxArtifactFiles;
        site_helper = {
          timeout_sec = cfg.siteHelper.timeoutSec;
          dump_timeout_sec = cfg.siteHelper.dumpTimeoutSec;
        };
        backups =
          if cfg.backups.destinations == { } then
            null
          else
            {
              destinations = lib.mapAttrs (_: d: {
                inherit (d) repo prune;
                passphrase = d.passphraseFile != null;
                ssh_key = d.sshKeyFile != null;
              }) cfg.backups.destinations;
              retention = {
                inherit (cfg.backups.retention)
                  within
                  daily
                  weekly
                  monthly
                  yearly
                  ;
              };
              stale_after_hours = cfg.backups.staleAfterHours;
              compact_every_days = cfg.backups.compactEveryDays;
            };
        executors = lib.mapAttrs (_: e: {
          inherit (e) socket address;
          cert = e.certFile;
          key = e.keyFile;
          server_cert = e.serverCertFile;
          insecure = e.insecureTransport;
        }) cfg.executors;
        agent =
          if cfg.agent.enable then
            {
              jobs_dir = cfg.agent.jobsDir;
              inherit (cfg.agent) socket listen workers;
              cert = cfg.agent.certFile;
              key = cfg.agent.keyFile;
              client_cert = cfg.agent.clientCertFile;
              insecure = cfg.agent.insecureTransport;
              max_skew = cfg.agent.maxSkew;
            }
          else
            null;
        previews =
          if cfg.previews.enable || cfg.agent.previews.enable then
            let
              pv = cfg.previews;
              runs = cfg.agent.previews.enable;
              # the programs matter on the executor only: the main host's config must not pull their closures
              pkg = p: if runs then "${p}" else "/nonexistent";
            in
            {
              inherit (pv) executor;
              scratch_dir = pv.scratchDir;
              run_dir = pv.runDir;
              inherit (pv) socket user;
              web_group = config.services.nginx.group;
              default_ttl = pv.defaultTtlSeconds;
              max_ttl = pv.maxTtlSeconds;
              max_previews = pv.maxPreviews;
              mariadb = pkg cfg.agent.previews.mariadbPackage;
              php = pkg cfg.agent.previews.phpPackage;
              php_ini = pkg cfg.agent.previews.phpIni;
              nginx = pkg cfg.agent.previews.nginxPackage;
            }
          else
            null;
        # every site of the registry; kinds add their own fields through `settings`
        sites = lib.mapAttrs (
          name: e:
          {
            inherit (e) kind domain capabilities;
            prod_url = e.prodUrl;
            deploy =
              if e.ci == null then
                null
              else
                {
                  inherit (e.ci) envs repo;
                  public_apex = e.ci.publicApex;
                  preview_ttl_days = e.ci.previewTtlDays;
                  prod_branches = e.ci.prodBranches;
                  artifact_url_prefix = "${cfg.artifactUrlBase}/${e.ci.repo}/";
                };
            helper =
              if e.helper == null then
                null
              else
                {
                  inherit (e.helper) user;
                  socket = "${cfg.siteHelper.socketDir}/${name}.sock";
                };
          }
          // e.settings
        ) cfg.registry;
      };
      description = "Contents of the config JSON, generated from the options.";
    };
    configFile = mkOption {
      type = types.path;
      internal = true;
      readOnly = true;
      default = (pkgs.formats.json { }).generate "muelle-config.json" cfg.settings;
      defaultText = lib.literalExpression "JSON of config.services.muelle.settings";
      description = "The config JSON passed as `MUELLE_CONFIG`.";
    };
  };

  config = mkIf (cfg.enable || cfg.agent.enable) {
    # wins over a plain muelle package in systemPackages
    environment.systemPackages = [ (lib.hiPrio cli) ];
  };
}
