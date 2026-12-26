# Executors: where heavy work (backup previews, later staging updates) runs.
# An executor is reached through an agent (`muelle-agent`): on this host over a
# unix socket, or on another host over mutual TLS with self-signed
# certificates pinned on both sides (see ADR 0003). This host runs an agent
# with `agent.enable`; the executor `local` is then declared for it.
{
  config,
  lib,
  ...
}:
let
  inherit (lib) mkOption mkIf types;
  cfg = config.services.muelle;
  acfg = cfg.agent;

  executorModule = {
    options = {
      socket = mkOption {
        type = types.nullOr types.str;
        default = null;
        description = "Unix socket of an agent on this host. Exactly one of `socket` and `address`.";
      };
      address = mkOption {
        type = types.nullOr types.str;
        default = null;
        example = "agent.example.com:8443";
        description = "`host:port` of an agent on another host. Exactly one of `socket` and `address`.";
      };
      certFile = mkOption {
        type = types.nullOr types.path;
        default = null;
        description = ''
          This host's client certificate, for `address`. A file readable by the
          `muelle` user, outside the Nix store; `muelle certs` creates the pair.
        '';
      };
      keyFile = mkOption {
        type = types.nullOr types.path;
        default = null;
        description = "Private key of `certFile`, readable by the `muelle` user, outside the Nix store.";
      };
      serverCertFile = mkOption {
        type = types.nullOr types.path;
        default = null;
        description = "The agent's certificate, pinned: the only one this host accepts from `address`.";
      };
      dataAddress = mkOption {
        type = types.nullOr types.str;
        default = null;
        example = "agent.example.com:8444";
        description = ''
          `host:port` of the `agent.previews.dataListen` of this executor, for `address`
          executors: where the main host's nginx proxies previews. `host` must be a DNS
          name in the agent certificate's SAN.
        '';
      };
      insecureTransport = mkOption {
        type = types.bool;
        default = false;
        description = ''
          Talk plain HTTP to `address`, without encryption or authentication of either side.
          Only on a network that already provides both: the job API can start
          previews that expose backup contents.
        '';
      };
    };
  };
in
{
  options.services.muelle = {
    executors = mkOption {
      type = types.attrsOf (types.submodule executorModule);
      default = { };
      description = "Executors muelle can send jobs to, by name. `local` exists when `agent.enable` is set.";
    };

    agent = {
      enable = mkOption {
        type = types.bool;
        default = false;
        description = ''
          Run `muelle-agent` on this host: it runs the jobs it receives (backup
          previews) on a unix socket for this host and, with `listen`, for
          the main host. A secondary executor host enables this and
          `services.muelle.enable`; the main host declares it under `executors`.
        '';
      };
      listen = mkOption {
        type = types.nullOr types.str;
        default = null;
        example = "0.0.0.0:8443";
        description = "`host:port` to accept jobs on from other hosts, over mutual TLS. Null: this host only. muelle does not open the firewall.";
      };
      certFile = mkOption {
        type = types.nullOr types.path;
        default = null;
        description = "Server certificate for `listen`, readable by the `muelle` user, outside the Nix store. Its SAN must name what the main host connects to.";
      };
      keyFile = mkOption {
        type = types.nullOr types.path;
        default = null;
        description = "Private key of `certFile`.";
      };
      clientCertFile = mkOption {
        type = types.nullOr types.path;
        default = null;
        description = "The main host's certificate, pinned: the only client the agent accepts.";
      };
      insecureTransport = mkOption {
        type = types.bool;
        default = false;
        description = "Serve plain HTTP on `listen` (see `executors.<name>.insecureTransport`).";
      };
      maxSkew = mkOption {
        type = types.ints.positive;
        default = 300;
        description = "Seconds a job's timestamp may differ from this host's clock.";
      };
      workers = mkOption {
        type = types.ints.positive;
        default = 4;
        description = "Jobs run at once.";
      };
      socket = mkOption {
        type = types.str;
        internal = true;
        readOnly = true;
        default = "/run/muelle/agent.sock";
        description = "Unix socket of the agent of this host, group `muelle`.";
      };
      jobsDir = mkOption {
        type = types.str;
        internal = true;
        readOnly = true;
        default = "/var/lib/muelle-agent/jobs";
        description = "Where the agent keeps its job records and logs.";
      };
    };
  };

  config = lib.mkMerge [
    # a main host without a local agent reaches its executors too: the Python side
    # refuses a bad one in every command, so evaluation must refuse it first
    (mkIf (cfg.enable || acfg.enable) {
      assertions =
        lib.mapAttrsToList (n: e: {
          assertion = (e.socket == null) != (e.address == null);
          message = "services.muelle.executors.${n}: set exactly one of socket and address";
        }) cfg.executors
        ++ lib.mapAttrsToList (n: e: {
          assertion =
            e.address == null
            || e.insecureTransport
            || (e.certFile != null && e.keyFile != null && e.serverCertFile != null);
          message = "services.muelle.executors.${n}: address needs certFile, keyFile and serverCertFile (or insecureTransport)";
        }) cfg.executors;
    })
    (mkIf acfg.enable {
      services.muelle.executors.local.socket = lib.mkDefault acfg.socket;

      assertions = [
        {
          assertion =
            acfg.listen == null
            || acfg.insecureTransport
            || (acfg.certFile != null && acfg.keyFile != null && acfg.clientCertFile != null);
          message = "services.muelle.agent.listen needs certFile, keyFile and clientCertFile (or insecureTransport)";
        }
      ];

      # owned by muelle from the start: the agent's `RuntimeDirectory` would otherwise take it over,
      # and with it every socket already inside (the site helpers', whose group is their authorization)
      systemd.tmpfiles.rules = [ "d /run/muelle 0755 muelle muelle -" ];

      # Long-running, unlike the one-shot units: a switch restarts it. Jobs it was
      # running fail ("agent restarted"); previews already started are units of their own.
      systemd.services.muelle-agent = {
        description = "muelle agent (executor of jobs)";
        wantedBy = [ "multi-user.target" ];
        after = [ "network.target" ];
        environment.MUELLE_CONFIG = "${cfg.configFile}";
        serviceConfig = {
          ExecStart = "${cfg.package}/bin/muelle-agent";
          User = "muelle";
          Group = "muelle";
          StateDirectory = "muelle-agent";
          RuntimeDirectory = "muelle";
          RuntimeDirectoryPreserve = true;
          UMask = "0007";
          Restart = "on-failure";
          NoNewPrivileges = true;
          PrivateTmp = true;
          PrivateDevices = true;
          ProtectSystem = "strict";
          ProtectHome = true;
          ProtectKernelTunables = true;
          ProtectControlGroups = true;
          RestrictSUIDSGID = true;
          CapabilityBoundingSet = "";
          RestrictAddressFamilies = [
            "AF_UNIX"
            "AF_INET"
            "AF_INET6"
          ];
        };
      };
    })
  ];
}
