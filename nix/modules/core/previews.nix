# Backup previews (experimental, ADR 0003): a temporary copy of a WordPress site
# as of a backup, served at `<label>.<domain>` and removed when its TTL ends.
#
# Two roles, which one host may have both of:
#
# - `previews.enable` (main host): `muelle preview`, the vhost that proxies
#   `<label>.<domain>` to the preview and injects the banner;
# - `agent.previews.enable` (the host that runs them, with `agent.enable`):
#   the units of a preview, the privileged helper only the agent may reach, and
#   the sweep that ends expired previews.
#
# A preview is `muelle-preview@<label>.target`: archive mount, overlay,
# MariaDB, dump import, php-fpm and nginx, each a template unit below. They
# are one-shot or long-running but never restarted by a switch (#81): a
# running preview keeps its old units until it ends.
{
  config,
  lib,
  pkgs,
  ...
}:
let
  inherit (lib) mkOption mkIf types;
  cfg = config.services.muelle;
  pcfg = cfg.previews;
  acfg = cfg.agent;
  muelle = cfg.package;

  scratch = pcfg.scratchDir;
  run = pcfg.runDir;
  user = pcfg.user;
  storeUser = "muelle-backup";

  executor = cfg.executors.${pcfg.executor} or null;
  remote = executor != null && executor.address != null;

  step = name: "${muelle}/bin/muelle-preview-step ${name} %i";

  credentials = lib.concatLists (
    lib.mapAttrsToList (
      n: d:
      lib.optional (d.passphraseFile != null) "pass-${n}:${d.passphraseFile}"
      ++ lib.optional (d.sshKeyFile != null) "key-${n}:${d.sshKeyFile}"
    ) cfg.backups.destinations
  );

  # the package's own ini (it loads the extensions) plus the options below, like the host's pools
  phpIni = pkgs.runCommand "muelle-preview-php.ini" { } ''
    cat ${acfg.previews.phpPackage}/etc/php.ini > $out
    cat >> $out <<'EOF'
    memory_limit = ${pcfg.phpMemoryLimit}
    upload_max_filesize = 64M
    post_max_size = 64M
    display_errors = Off
    ${pcfg.phpOptions}
    EOF
  '';

  # what every preview unit shares: switches never touch it, it ends with its target
  unit =
    extra:
    lib.recursiveUpdate {
      restartIfChanged = false;
      stopIfChanged = false;
      partOf = [ "muelle-preview@%i.target" ];
      environment.MUELLE_CONFIG = "${cfg.configFile}";
      path = [
        pkgs.coreutils
        pkgs.gnused
        pkgs.gnugrep
      ];
    } extra;

  # services of a preview that only read the scratch directory and write their own files
  sandbox = {
    User = user;
    Group = user;
    PrivateNetwork = true;
    PrivateTmp = true;
    PrivateDevices = true;
    NoNewPrivileges = true;
    ProtectSystem = "strict";
    ProtectHome = true;
    ProtectKernelTunables = true;
    ProtectKernelModules = true;
    ProtectControlGroups = true;
    RestrictSUIDSGID = true;
    RestrictAddressFamilies = [ "AF_UNIX" ];
    CapabilityBoundingSet = "";
    LockPersonality = true;
    UMask = "0027";
    ReadWritePaths = [
      "${run}/%i"
      "${scratch}/%i/db"
    ];
    # the backstop of the sweep: no preview outlives the longest TTL
    RuntimeMaxSec = pcfg.maxTtlSeconds + 600;
    MemoryMax = pcfg.memoryMax;
  };

  # A small square in the bottom left corner; hovering (or focusing, for touch) it opens a card
  # with the details. Inside a shadow root, so the page's CSS neither reaches it nor is reached.
  bannerJs = pkgs.writeText "muelle-preview-banner.js" ''
    (function () {
      var host = document.createElement('div');
      host.setAttribute('style', 'all:initial;position:fixed;left:12px;bottom:12px;z-index:2147483647');
      var root = host.attachShadow({mode: 'closed'});
      var style = document.createElement('style');
      style.textContent =
        '.card{box-sizing:border-box;display:flex;width:36px;height:36px;overflow:hidden;border-radius:8px;' +
        'background:#7a1f1f;color:#fff;font:13px/1.45 system-ui,sans-serif;outline:none;' +
        'box-shadow:0 2px 10px rgba(0,0,0,.35);transition:width .15s ease}' +
        '.card:hover,.card:focus,.card:focus-within{width:min(440px,calc(100vw - 24px));height:auto;min-height:36px}' +
        '.icon{flex:none;width:36px;height:36px;display:flex;align-items:center;justify-content:center}' +
        '.body{display:none;padding:8px 12px 9px 2px}' +
        '.card:hover .body,.card:focus .body,.card:focus-within .body{display:block}' +
        '.body b{display:block}' +
        '.body a{color:#fff}' +
        '@media (prefers-reduced-motion:reduce){.card{transition:none}}';
      var card = document.createElement('div');
      card.className = 'card';
      card.tabIndex = 0;
      card.setAttribute('role', 'note');
      card.setAttribute('aria-label', 'Backup preview');
      var icon = document.createElement('div');
      icon.className = 'icon';
      icon.innerHTML = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#fff" ' +
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/>' +
        '<path d="M12 7v5l3 2"/></svg>';
      var body = document.createElement('div');
      body.className = 'body';
      card.appendChild(icon);
      card.appendChild(body);
      root.appendChild(style);
      root.appendChild(card);
      document.documentElement.appendChild(host);

      function text(p) {
        var left = Math.max(0, Math.round((Date.parse(p.expires) - Date.now()) / 60000));
        body.textContent = ${"''"};
        var title = document.createElement('b');
        title.textContent = 'Backup preview of ' + p.site;
        body.appendChild(title);
        body.appendChild(document.createTextNode('as of ' + p.created + ' (' + p.archive +
          '), ends in ' + left + ' min. Nothing here reaches the live site; mail and outside requests ' +
          'are blocked. '));
        var a = document.createElement('a');
        a.href = 'https://${cfg.domain}/';
        a.textContent = 'muelle';
        body.appendChild(a);
      }
      fetch('/__muelle/preview.json', {cache: 'no-store'}).then(function (r) { return r.json(); }).then(function (p) {
        text(p);
        setInterval(function () { text(p); }, 30000);
      }).catch(function () { body.textContent = 'Backup preview'; });
    })();
  '';

  banner = ''
    proxy_set_header Accept-Encoding "";
    proxy_hide_header Content-Security-Policy;
    proxy_hide_header Content-Security-Policy-Report-Only;
    sub_filter_once off;
    sub_filter_types text/css application/javascript text/javascript application/json;
    sub_filter '</body>' '<script src="/__muelle/banner.js" defer></script></body>';
    sub_filter '//$upstream_http_x_muelle_origin' '//$host';
    sub_filter '\/\/$upstream_http_x_muelle_origin' '\/\/$host';
    add_header X-Robots-Tag "noindex, nofollow" always;
    add_header Cache-Control "no-store" always;
  '';

  labelRegex = "bk[0-9]{14}-[a-z0-9]+(-[a-z0-9]+)*";
in
{
  options.services.muelle.previews = {
    enable = mkOption {
      type = types.bool;
      default = false;
      description = ''
        **Experimental.** `muelle preview` and the vhost that serves previews at
        `<label>.<domain>` (covered by the wildcard certificate of `acmeHost`),
        gated by `gateVhost`. The host that runs them is `executor`.
      '';
    };
    executor = mkOption {
      type = types.str;
      default = "local";
      description = "The executor (`services.muelle.executors`) that runs previews.";
    };
    defaultTtlSeconds = mkOption {
      type = types.ints.positive;
      default = 3600;
      description = "How long a preview lives unless `--ttl` says otherwise.";
    };
    maxTtlSeconds = mkOption {
      type = types.ints.positive;
      default = 86400;
      description = "The longest a preview may live, from its start or its last extension.";
    };
    maxPreviews = mkOption {
      type = types.ints.positive;
      default = 3;
      description = "Previews running at once on an executor.";
    };
    memoryMax = mkOption {
      type = types.str;
      default = "1G";
      description = "`MemoryMax` of each service of a preview.";
    };
    phpMemoryLimit = mkOption {
      type = types.str;
      default = "256M";
      description = "PHP's `memory_limit` in previews.";
    };
    phpOptions = mkOption {
      type = types.lines;
      default = "";
      description = "Extra `php.ini` lines for previews.";
    };
    scratchDir = mkOption {
      type = types.str;
      internal = true;
      readOnly = true;
      default = "/var/lib/muelle-preview";
      description = "Writable layers and databases of previews, on the executor.";
    };
    runDir = mkOption {
      type = types.str;
      internal = true;
      readOnly = true;
      default = "/run/muelle/preview";
      description = "Sockets and generated configuration of previews, on the executor.";
    };
    socket = mkOption {
      type = types.str;
      internal = true;
      readOnly = true;
      default = "/run/muelle/preview.sock";
      description = "Socket of the privileged helper, on the executor.";
    };
    user = mkOption {
      type = types.str;
      internal = true;
      readOnly = true;
      default = "muelle-preview";
      description = "User every preview service runs as.";
    };
  };

  options.services.muelle.agent.previews = {
    enable = mkOption {
      type = types.bool;
      default = false;
      description = ''
        **Experimental.** Run previews on this host: the agent accepts the
        `preview.*` actions and a root helper (reachable by the `muelle` group
        only) starts and stops their units. Needs `agent.enable` and
        `backups.destinations`: the host holds the repository secrets.
      '';
    };
    mariadbPackage = mkOption {
      type = types.package;
      default = pkgs.mariadb;
      defaultText = lib.literalExpression "pkgs.mariadb";
      description = "MariaDB of previews, apart from the host's own.";
    };
    phpPackage = mkOption {
      type = types.package;
      default = config.services.phpfpm.phpPackage;
      defaultText = lib.literalExpression "config.services.phpfpm.phpPackage";
      description = "PHP (with php-fpm) of previews.";
    };
    nginxPackage = mkOption {
      type = types.package;
      default = pkgs.nginx;
      defaultText = lib.literalExpression "pkgs.nginx";
      description = "nginx of the instance each preview runs on a unix socket.";
    };
    phpIni = mkOption {
      type = types.path;
      internal = true;
      readOnly = true;
      default = phpIni;
      description = "The php.ini of previews.";
    };
    dataListen = mkOption {
      type = types.nullOr types.str;
      default = null;
      example = "0.0.0.0:8444";
      description = ''
        `host:port` where this host's nginx serves previews to the main host
        (mutual TLS: `agent.certFile` and `agent.clientCertFile`). Null: only through the
        unix sockets of this host (the executor is this host). Needs `services.nginx.enable`.
      '';
    };
  };

  config = lib.mkMerge [
    {
      assertions = [
        {
          assertion = !pcfg.enable || cfg.enable;
          message = "services.muelle.previews needs services.muelle.enable: it serves the previews";
        }
      ];
    }

    # --- the main host --------------------------------------------------------
    (mkIf (cfg.enable && pcfg.enable) {
      assertions = [
        {
          assertion = executor != null;
          message = "services.muelle.previews.executor ${pcfg.executor} is not in services.muelle.executors";
        }
        {
          assertion = !remote || executor.dataAddress != null;
          message = "services.muelle.executors.${pcfg.executor}.dataAddress is required to serve its previews";
        }
        {
          assertion = cfg.backups.destinations != { };
          message = "services.muelle.previews needs services.muelle.backups.destinations";
        }
      ];

      services.nginx.virtualHosts."muelle-previews" = _: {
        imports = [
          {
            # quoted: nginx would read the `{14}` as the start of a block
            serverName = ''"~^(?<muelle_label>${labelRegex})\.${
              lib.replaceStrings [ "." ] [ "\\." ] cfg.domain
            }$"'';
            useACMEHost = cfg.acmeHost;
            forceSSL = true;
            locations."= /__muelle/banner.js" = {
              alias = "${bannerJs}";
              extraConfig = ''
                default_type application/javascript;
                add_header Cache-Control "no-store" always;
              '';
            };
            locations."/" = {
              proxyPass =
                if remote then "https://${executor.dataAddress}" else "http://unix:${run}/$muelle_label/web.sock:";
              recommendedProxySettings = true;
              extraConfig =
                banner
                + lib.optionalString remote ''
                  proxy_ssl_certificate ${executor.certFile};
                  proxy_ssl_certificate_key ${executor.keyFile};
                  proxy_ssl_trusted_certificate ${executor.serverCertFile};
                  proxy_ssl_verify on;
                  proxy_ssl_server_name on;
                  proxy_ssl_name ${lib.head (lib.splitString ":" executor.dataAddress)};
                '';
            };
          }
          cfg.gateVhost
        ];
      };
    })

    # --- the host that runs previews -------------------------------------------
    (mkIf acfg.previews.enable {
      assertions = [
        {
          assertion = acfg.enable;
          message = "services.muelle.agent.previews needs services.muelle.agent.enable";
        }
        {
          assertion = cfg.backups.destinations != { };
          message = "services.muelle.agent.previews needs services.muelle.backups.destinations: it mounts archives";
        }
        {
          assertion = acfg.previews.dataListen == null || config.services.nginx.enable;
          message = "services.muelle.agent.previews.dataListen needs services.nginx.enable";
        }
        {
          assertion =
            acfg.previews.dataListen == null
            || (acfg.certFile != null && acfg.keyFile != null && acfg.clientCertFile != null);
          message = "services.muelle.agent.previews.dataListen needs agent.certFile, keyFile and clientCertFile";
        }
      ];

      users.users.${user} = {
        isSystemUser = true;
        group = user;
        description = "muelle backup previews";
      };
      users.groups.${user} = { };
      systemd.tmpfiles.rules = [
        "d ${scratch} 0755 root root -"
        "d ${scratch}/records 0755 root root -"
        "d ${run} 0755 root root -"
      ];

      # the units that make mounts in the host's namespace take no mount-namespace sandboxing
      # (ProtectSystem, PrivateTmp...): what they mount would stay in their own
      systemd.services."muelle-preview-store@" = unit {
        description = "muelle preview %i: archive mounted read-only";
        path = [
          pkgs.borgbackup
          pkgs.openssh
          pkgs.coreutils
        ];
        environment.BORG_BASE_DIR = "/var/lib/muelle-backup";
        serviceConfig = {
          ExecStart = step "store";
          # `-`: already unmounted is fine
          ExecStopPost = "-${pkgs.util-linux}/bin/umount -l ${scratch}/%i/mnt";
          User = storeUser;
          Group = storeUser;
          LoadCredential = credentials;
          CapabilityBoundingSet = [ "CAP_SYS_ADMIN" ];
          AmbientCapabilities = [ "CAP_SYS_ADMIN" ];
          NoNewPrivileges = true;
          RuntimeMaxSec = pcfg.maxTtlSeconds + 600;
        };
      };

      systemd.services."muelle-preview-overlay@" = unit {
        description = "muelle preview %i: writable overlay on the archive";
        requires = [ "muelle-preview-store@%i.service" ];
        bindsTo = [ "muelle-preview-store@%i.service" ];
        after = [ "muelle-preview-store@%i.service" ];
        path = [ pkgs.util-linux ];
        serviceConfig = {
          Type = "oneshot";
          RemainAfterExit = true;
          ExecStart = step "overlay";
          ExecStop = step "unoverlay";
          TimeoutStartSec = 180;
          CapabilityBoundingSet = [
            "CAP_SYS_ADMIN"
            "CAP_DAC_OVERRIDE"
          ];
          NoNewPrivileges = true;
        };
      };

      systemd.services."muelle-preview-db@" = unit {
        description = "muelle preview %i: ephemeral MariaDB";
        path = [
          pkgs.coreutils
          pkgs.gnused
          pkgs.gnugrep
          pkgs.hostname
        ];
        serviceConfig = sandbox // {
          ExecStartPre = step "db-prepare";
          ExecStart = step "db";
          TimeoutStartSec = 120;
        };
      };

      systemd.services."muelle-preview-import@" = unit {
        description = "muelle preview %i: import the archive's database dump";
        requires = [
          "muelle-preview-db@%i.service"
          "muelle-preview-overlay@%i.service"
        ];
        after = [
          "muelle-preview-db@%i.service"
          "muelle-preview-overlay@%i.service"
        ];
        serviceConfig = sandbox // {
          Type = "oneshot";
          RemainAfterExit = true;
          ExecStart = step "import";
          TimeoutStartSec = 1800;
        };
      };

      systemd.services."muelle-preview-php@" = unit {
        description = "muelle preview %i: php-fpm without network";
        requires = [ "muelle-preview-import@%i.service" ];
        after = [ "muelle-preview-import@%i.service" ];
        serviceConfig = sandbox // {
          ExecStart = step "php";
        };
      };

      systemd.services."muelle-preview-web@" = unit {
        description = "muelle preview %i: web server on a unix socket";
        requires = [ "muelle-preview-php@%i.service" ];
        after = [ "muelle-preview-php@%i.service" ];
        serviceConfig = sandbox // {
          ExecStart = step "web";
        };
      };

      systemd.targets."muelle-preview@" = {
        description = "muelle backup preview %i";
        requires = map (n: "muelle-preview-${n}@%i.service") [
          "store"
          "overlay"
          "db"
          "import"
          "php"
          "web"
        ];
        after = map (n: "muelle-preview-${n}@%i.service") [ "web" ];
      };

      # the helper: one request per connection, as root, for the muelle group only
      systemd.sockets.muelle-preview-helper = {
        description = "muelle preview helper";
        wantedBy = [ "sockets.target" ];
        socketConfig = {
          ListenStream = pcfg.socket;
          Accept = true;
          SocketUser = "root";
          SocketGroup = "muelle";
          SocketMode = "0660";
          MaxConnections = 4;
        };
      };
      systemd.services."muelle-preview-helper@" = {
        description = "muelle preview helper";
        restartIfChanged = false;
        environment.MUELLE_CONFIG = "${cfg.configFile}";
        path = [
          pkgs.systemd
          pkgs.util-linux
        ];
        serviceConfig = {
          ExecStart = "${muelle}/bin/muelle-preview-helper";
          StandardInput = "socket";
          StandardOutput = "socket";
          StandardError = "journal";
          RuntimeMaxSec = 900;
          NoNewPrivileges = true;
          CapabilityBoundingSet = [
            "CAP_SYS_ADMIN"
            "CAP_CHOWN"
            "CAP_DAC_OVERRIDE"
            "CAP_FOWNER"
            "CAP_SETUID"
            "CAP_SETGID"
          ];
        };
      };

      # ends expired previews and removes what no record accounts for
      systemd.services.muelle-preview-sweep = {
        description = "End expired muelle previews";
        restartIfChanged = false;
        environment.MUELLE_CONFIG = "${cfg.configFile}";
        path = [
          pkgs.systemd
          pkgs.util-linux
        ];
        serviceConfig = {
          Type = "oneshot";
          ExecStart = "${muelle}/bin/muelle-preview-sweep";
        };
      };
      systemd.timers.muelle-preview-sweep = {
        wantedBy = [ "timers.target" ];
        timerConfig = {
          OnBootSec = "2min";
          OnUnitActiveSec = "1min";
        };
      };

      # data plane for another host: its nginx reaches the previews of this one
      services.nginx.virtualHosts."muelle-previews-data" = mkIf (acfg.previews.dataListen != null) (
        let
          hostPort = lib.splitString ":" acfg.previews.dataListen;
        in
        {
          serverName = ''"~^(?<muelle_label>${labelRegex})\..+$"'';
          listen = [
            {
              addr = lib.concatStringsSep ":" (lib.init hostPort);
              port = lib.toInt (lib.last hostPort);
              ssl = true;
            }
          ];
          onlySSL = true;
          sslCertificate = acfg.certFile;
          sslCertificateKey = acfg.keyFile;
          extraConfig = ''
            ssl_client_certificate ${acfg.clientCertFile};
            ssl_verify_client on;
          '';
          locations."/".proxyPass = "http://unix:${run}/$muelle_label/web.sock:";
          locations."/".recommendedProxySettings = true;
        }
      );
    })
  ];
}
