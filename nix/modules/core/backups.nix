# Backups of the sites with the `backup` capability: where they go
# (`destinations`, shared by every site), how long they are kept, and the units
# that run them. Off unless a destination is declared. The units run as their
# own user, which can read every site (CAP_DAC_READ_SEARCH) and write nothing
# but its state; repository secrets reach it as systemd credentials.
{
  config,
  lib,
  pkgs,
  ...
}:
let
  inherit (lib) mkOption mkIf types;
  cfg = config.services.muelle;
  bcfg = cfg.backups;
  muelle = cfg.package;
  backed = lib.filterAttrs (_: e: lib.elem "backup" e.capabilities) cfg.registry;

  destinationModule = {
    options = {
      repo = mkOption {
        type = types.str;
        example = "ssh://backup@nas.example.com/./muelle";
        description = "borg repository, shared by every site (archives are `<kind>_<site>_<timestamp>`).";
      };
      passphraseFile = mkOption {
        type = types.nullOr types.path;
        default = null;
        description = "File with the repository passphrase, read as root. Null: unencrypted repository.";
      };
      sshKeyFile = mkOption {
        type = types.nullOr types.path;
        default = null;
        description = "SSH private key for a remote repository, read as root. The host key must be in the host's known_hosts.";
      };
      prune = mkOption {
        type = types.enum [
          "host"
          "external"
        ];
        default = "host";
        description = ''
          `host`: muelle prunes the repository after each backup, with `retention`.
          `external`: never; use an append-only key and prune from a trusted machine,
          so a compromised web host cannot delete its own backups.
        '';
      };
    };
  };

  credentials = lib.concatLists (
    lib.mapAttrsToList (
      n: d:
      lib.optional (d.passphraseFile != null) "pass-${n}:${d.passphraseFile}"
      ++ lib.optional (d.sshKeyFile != null) "key-${n}:${d.sshKeyFile}"
    ) bcfg.destinations
  );

  service = exec: {
    # a switch must not kill a run in progress, nor wait hours for a new one
    restartIfChanged = false;
    environment = {
      MUELLE_CONFIG = "${cfg.configFile}";
      BORG_BASE_DIR = "/var/lib/muelle-backup";
    };
    path = [
      pkgs.borgbackup
      pkgs.openssh
    ];
    serviceConfig = {
      Type = "oneshot";
      ExecStart = "${muelle}/bin/muelle-backup ${exec}";
      User = "muelle-backup";
      Group = "muelle-backup";
      StateDirectory = "muelle-backup";
      LoadCredential = credentials;
      TimeoutStartSec = "6h";
      CapabilityBoundingSet = [ "CAP_DAC_READ_SEARCH" ];
      AmbientCapabilities = [ "CAP_DAC_READ_SEARCH" ];
      UMask = "0022";
      ReadWritePaths = [ "${cfg.stateDir}/backups" ];
      ProtectSystem = "strict";
      ProtectHome = true;
      PrivateTmp = true;
      PrivateDevices = true;
      NoNewPrivileges = true;
      RestrictSUIDSGID = true;
      ProtectKernelTunables = true;
      ProtectControlGroups = true;
    };
  };
in
{
  options.services.muelle.backups = {
    schedule = mkOption {
      type = types.str;
      default = "daily";
      description = "`OnCalendar` of `muelle-backup.timer`; every site is backed up in one run, in series.";
    };
    destinations = mkOption {
      type = types.attrsOf (types.submodule destinationModule);
      default = { };
      description = "Repositories every site is backed up to. Empty: muelle makes no backups.";
    };
    retention = {
      within = mkOption {
        type = types.nullOr types.str;
        default = "1d";
        description = "Keep every archive of this period (`borg prune --keep-within`); null: none.";
      };
      daily = mkOption {
        type = types.ints.unsigned;
        default = 7;
        description = "Daily archives kept per site (0: none).";
      };
      weekly = mkOption {
        type = types.ints.unsigned;
        default = 4;
        description = "Weekly archives kept per site (0: none).";
      };
      monthly = mkOption {
        type = types.ints.unsigned;
        default = 12;
        description = "Monthly archives kept per site (0: none).";
      };
      yearly = mkOption {
        type = types.ints.unsigned;
        default = 0;
        description = "Yearly archives kept per site (0: none).";
      };
    };
    compactEveryDays = mkOption {
      type = types.ints.unsigned;
      default = 7;
      description = ''
        Minimum days between `borg compact` of a destination that muelle prunes.
        Compacting only frees the space of deleted archives and is the costliest
        repository operation on a remote, so it runs at the end of the first
        backup run after this many days (0: after every run).
      '';
    };
    staleAfterHours = mkOption {
      type = types.ints.positive;
      default = 36;
      description = ''
        Age of a site's last archive after which the inventory reports it
        `stale`. About 1.5 times the interval of `schedule`: adjust it when
        you change the schedule.
      '';
    };
    dumpDir = mkOption {
      type = types.str;
      internal = true;
      readOnly = true;
      default = "/var/lib/muelle-backup-dumps";
      description = "Where each site's helper leaves its database dump, `<dumpDir>/<site>/db.sql`.";
    };
  };

  config = mkIf ((cfg.enable || cfg.agent.enable) && bcfg.destinations != { }) {
    users.users.muelle-backup = {
      isSystemUser = true;
      group = "muelle-backup";
      # reaches the helper sockets, and nothing else of muelle's
      extraGroups = [ "muelle-site" ];
    };
    users.groups.muelle-backup = { };

    systemd.tmpfiles.rules = [
      # owned by muelle, like stateDir (tmpfiles refuses other owners below it);
      # the backup user writes through its group
      "d ${cfg.stateDir}/backups 0775 muelle muelle-backup -"
      "d ${cfg.stateDir}/backups/locks 0770 muelle muelle-backup -"
      "d ${cfg.stateDir}/backups/inventory 0775 muelle muelle-backup -"
      "d ${cfg.stateDir}/backups/repositories 0775 muelle muelle-backup -"
      "d ${cfg.stateDir}/backups/orphans 0775 muelle muelle-backup -"
      "d ${bcfg.dumpDir} 0755 root root -"
      # borg's cache, shared with the preview mounts
      "d /var/lib/muelle-backup 0750 muelle-backup muelle-backup -"
    ]
    ++ lib.mapAttrsToList (
      name: e: "d ${bcfg.dumpDir}/${name} 0700 ${e.helper.user} ${e.helper.user} -"
    ) backed;

    systemd.services.muelle-backup = mkIf (backed != { }) (
      service "run"
      // {
        description = "Back up every muelle site";
      }
    );
    systemd.services."muelle-backup@" = mkIf (backed != { }) (
      service "run %i"
      // {
        description = "Back up muelle site %i";
      }
    );
    # deletes the archives of a site that is no longer backed up, named
    # `<kind>_<site>` (see `muelle backups`, `destinations.<name>.orphans`)
    systemd.services."muelle-backup-orphan@" = mkIf (backed != { }) (
      service "orphan %i"
      // {
        description = "Delete the archives of removed muelle site %i";
      }
    );
    systemd.timers.muelle-backup = mkIf (backed != { }) {
      wantedBy = [ "timers.target" ];
      timerConfig = {
        OnCalendar = bcfg.schedule;
        Persistent = true;
        RandomizedDelaySec = "1h";
      };
    };

    systemd.services.muelle-backups-inventory = mkIf (backed != { }) (
      service "inventory"
      // {
        description = "Refresh muelle's backup inventory";
      }
    );
    systemd.timers.muelle-backups-inventory = mkIf (backed != { }) {
      wantedBy = [ "timers.target" ];
      timerConfig = {
        OnCalendar = "daily";
        Persistent = true;
        RandomizedDelaySec = "1h";
      };
    };

    assertions = [
      {
        # a host that only runs previews has the repositories but backs up nothing
        assertion = backed != { } || (cfg.agent.enable && cfg.agent.previews.enable);
        message = "services.muelle.backups.destinations is set but no site has backups (services.muelle.wordpress.sites.<name>.backup.enable)";
      }
    ];
  };
}
