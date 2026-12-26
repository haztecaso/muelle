# The site helper: per registry entry with a `helper`, a socket that only the
# muelle-site group (muelle and the backup user) can connect to and a service that runs one request per
# connection as the site's user, sandboxed (`muelle-site-helper`).
{
  config,
  lib,
  ...
}:
let
  inherit (lib) mkOption mkIf types;
  cfg = config.services.muelle;
  hcfg = cfg.siteHelper;
  helped = lib.filterAttrs (_: e: e.helper != null) cfg.registry;
in
{
  options.services.muelle.siteHelper = {
    socketDir = mkOption {
      type = types.str;
      internal = true;
      readOnly = true;
      default = "/run/muelle/site";
      description = "Directory of the helper sockets, `<name>.sock`.";
    };
    memoryMax = mkOption {
      type = types.str;
      default = "512M";
      description = "`MemoryMax` of each helper request.";
    };
    cpuQuota = mkOption {
      type = types.str;
      default = "50%";
      description = "`CPUQuota` of each helper request.";
    };
    timeoutSec = mkOption {
      type = types.ints.positive;
      default = 120;
      description = ''
        Seconds a helper request may run before the helper stops it, and answers with a timeout.
        The `dump` of a backed-up site has `dumpTimeoutSec` instead. systemd's `RuntimeMaxSec` of the
        request is the longest of them plus 30 seconds, as a backstop.
      '';
    };
    dumpTimeoutSec = mkOption {
      type = types.ints.positive;
      default = 3600;
      description = ''
        Seconds the database dump of a backed-up WordPress site may run. A dump that takes longer
        is stopped, and the backup of that site fails with a timeout. At least `timeoutSec`.
      '';
    };
    maxConnections = mkOption {
      type = types.ints.positive;
      default = 4;
      description = "Requests served at once per site (`MaxConnections`); further connections are refused until one ends.";
    };
  };

  config = mkIf cfg.enable {
    assertions = [
      {
        assertion = hcfg.dumpTimeoutSec >= hcfg.timeoutSec;
        message = "services.muelle.siteHelper.dumpTimeoutSec (${toString hcfg.dumpTimeoutSec}) must be at least timeoutSec (${toString hcfg.timeoutSec}).";
      }
    ];

    systemd.sockets = lib.mapAttrs' (
      name: _:
      lib.nameValuePair "muelle-site-${name}" {
        description = "muelle site helper of ${name}";
        wantedBy = [ "sockets.target" ];
        socketConfig = {
          ListenStream = "${hcfg.socketDir}/${name}.sock";
          Accept = true;
          # the socket's permissions are the authorization: muelle's processes only
          SocketUser = "root";
          SocketGroup = "muelle-site";
          SocketMode = "0660";
          DirectoryMode = "0755";
          MaxConnections = hcfg.maxConnections;
        };
      }
    ) helped;

    # one instance per connection (Accept=yes), as the site's user
    systemd.services = lib.mapAttrs' (
      name: e:
      lib.nameValuePair "muelle-site-${name}@" {
        description = "muelle site helper of ${name}";
        path = e.helper.packages;
        environment = {
          MUELLE_CONFIG = "${cfg.configFile}";
          HOME = "/tmp";
        }
        // e.helper.environment;
        serviceConfig = {
          ExecStart = "${cfg.package}/bin/muelle-site-helper ${name}";
          User = e.helper.user;
          StandardInput = "socket";
          StandardOutput = "socket";
          StandardError = "journal";
          RuntimeMaxSec =
            (if builtins.elem "backup" e.capabilities then hcfg.dumpTimeoutSec else hcfg.timeoutSec) + 30;
          MemoryMax = hcfg.memoryMax;
          CPUQuota = hcfg.cpuQuota;
          UMask = "0077";
          # read-only except what the kind asks for (e.g. backups: the site root, for
          # maintenance mode, and its dump directory)
          ProtectSystem = "strict";
          ReadWritePaths = e.helper.writePaths;
          ProtectHome = true;
          PrivateTmp = true;
          PrivateDevices = true;
          NoNewPrivileges = true;
          CapabilityBoundingSet = "";
          RestrictSUIDSGID = true;
          RestrictNamespaces = true;
          RestrictRealtime = true;
          LockPersonality = true;
          ProtectKernelTunables = true;
          ProtectKernelModules = true;
          ProtectKernelLogs = true;
          ProtectControlGroups = true;
          ProtectClock = true;
          ProtectHostname = true;
          SystemCallArchitectures = "native";
          # unix: MariaDB's socket; inet: update checks (api.wordpress.org)
          RestrictAddressFamilies = [
            "AF_UNIX"
            "AF_INET"
            "AF_INET6"
          ];
        };
      }
    ) helped;
  };
}
