# Module evaluation tests: no VM, run by `nix flake check` (also --no-build).
{
  pkgs,
  nixosSystem,
  muelleModule,
}:
let
  inherit (pkgs) lib;

  base = {
    nixpkgs.hostPlatform = pkgs.stdenv.hostPlatform.system;
    system.stateVersion = "26.11";
    services.muelle = {
      enable = true;
      domain = "muelle.test";
      acmeHost = "muelle.test";
      static.sites = lib.mkDefault {
        demo = {
          repo = "owner/demo";
          secretFile = "/run/secrets/demo";
          domain = "demo.test";
          previewApex = "demo.test";
        };
        pub = {
          repo = "owner/pub";
          secretFile = "/run/secrets/pub";
          domain = "pub.test";
          previewApex = "pub.test";
          publicPreviews = true;
        };
        prodonly = {
          repo = "owner/prodonly";
          secretFile = "/run/secrets/prodonly";
          prodUrl = "https://prodonly.test";
          envs = [ "prod" ];
          prodBranches = null;
        };
      };
    };
  };

  eval =
    module:
    (nixosSystem {
      modules = [
        muelleModule
        base
        module
      ];
    }).config;

  default = eval { };

  wordpress = {
    # the host picks the MariaDB package
    services.mysql.package = pkgs.mariadb;
    services.muelle.wordpress.sites = {
      blog.domain = "www.blog.test";
      shop = {
        domain = "shop.test";
        appName = "wpstore";
        maxUploadMB = 400;
        caching.enable = true;
        caching.excludeRedirects = true;
        headers.X-Content-Type-Options = "nosniff";
      };
    };
  };
  vhosts = c: c.services.nginx.virtualHosts;

  failedAssertions =
    module:
    map (a: a.message) (
      lib.filter (a: !a.assertion && lib.hasPrefix "services.muelle" a.message) (eval module).assertions
    );

  # vhosts declared by muelle for the default config
  muelleVhosts =
    c:
    lib.attrVals [
      "muelle.test"
      "demo.test"
      "muelle-preview-demo"
      "muelle-apex-demo"
      "muelle-apex-pub"
    ] (vhosts c);

  tests = {
    testAssertionsPass = {
      expr = failedAssertions { };
      expected = [ ];
    };
    testEmptySites = {
      expr = failedAssertions { services.muelle.static.sites = lib.mkForce { }; };
      expected = [ "services.muelle: no sites declared (e.g. services.muelle.static.sites)" ];
    };
    testInvalidNames = {
      expr = failedAssertions {
        services.muelle.static.sites = lib.mkForce {
          Bad_name = {
            repo = "o/a";
            secretFile = "/s";
            prodUrl = "https://a";
          };
          next = {
            repo = "o/b";
            secretFile = "/s";
            prodUrl = "https://b";
          };
        };
      };
      expected = [
        "services.muelle.static.sites.Bad_name: name must match [a-z0-9][a-z0-9-]* and not be prod or next"
        "services.muelle.static.sites.next: name must match [a-z0-9][a-z0-9-]* and not be prod or next"
      ];
    };
    testDuplicateDomains = {
      expr = failedAssertions {
        services.muelle.static.sites = lib.mkForce {
          a = {
            repo = "o/a";
            secretFile = "/s";
            domain = "same.test";
          };
          b = {
            repo = "o/b";
            secretFile = "/s";
            domain = "same.test";
          };
          # sites without a domain don't clash
          c = {
            repo = "o/c";
            secretFile = "/s";
            prodUrl = "https://c";
          };
          d = {
            repo = "o/d";
            secretFile = "/s";
            prodUrl = "https://d";
          };
        };
      };
      expected = [
        "services.muelle: services.muelle.static.sites.a, services.muelle.static.sites.b share the domain same.test"
      ];
    };
    testPreviewApexAssertions = {
      expr = failedAssertions {
        services.muelle.static.sites = lib.mkForce {
          a = {
            repo = "o/a";
            secretFile = "/s";
            prodUrl = "https://a";
            previewApex = "same.test";
          };
          b = {
            repo = "o/b";
            secretFile = "/s";
            prodUrl = "https://b";
            previewApex = "same.test";
          };
          c = {
            repo = "o/c";
            secretFile = "/s";
            prodUrl = "https://c";
            publicPreviews = true;
          };
        };
      };
      expected = [
        "services.muelle.static.sites: two sites share the same previewApex"
        "services.muelle.static.sites.c: publicPreviews needs previewApex"
      ];
    };

    # a second kind, standing in for the ones to come
    testDuplicateNamesAcrossKinds = {
      expr = failedAssertions {
        services.muelle.registryEntries = [
          {
            name = "demo";
            kind = "other";
          }
        ];
      };
      expected = [
        "services.muelle: site demo is declared more than once (services.muelle.static.sites.demo, services.muelle.other.sites.demo); site names are unique across kinds"
      ];
    };
    testDomainsUniqueAcrossKinds = {
      expr = failedAssertions {
        services.muelle.registryEntries = [
          {
            name = "blog";
            kind = "other";
            domain = "demo.test";
          }
        ];
      };
      expected = [
        "services.muelle: services.muelle.static.sites.demo, services.muelle.other.sites.blog share the domain demo.test"
      ];
    };
    testDeployNeedsCi = {
      expr = failedAssertions {
        services.muelle.registryEntries = [
          {
            name = "blog";
            kind = "other";
            capabilities = [ "deploy" ];
          }
        ];
      };
      expected = [ "services.muelle.other.sites.blog: the deploy capability needs ci and prodUrl" ];
    };
    # v4.0.0 renames fail evaluation with a pointer to the new option
    testRemovedOptions =
      let
        messages = module: map (a: a.message) (lib.filter (a: !a.assertion) (eval module).assertions);
      in
      {
        expr = {
          sites = lib.any (lib.hasInfix "services.muelle.static.sites") (messages {
            services.muelle.sites.demo.repo = "owner/demo";
          });
          previewVhost = lib.any (lib.hasInfix "services.muelle.gateVhost") (messages {
            services.muelle.previewVhost.basicAuthFile = "/run/htpasswd";
          });
          securityHeaders = lib.any (lib.hasInfix "services.muelle.headers") (messages {
            services.muelle.securityHeaders = "";
          });
          siteSecurityHeaders =
            lib.elem
              "services.muelle.static.sites.demo.securityHeaders was removed in muelle 4.0.0: set services.muelle.static.sites.demo.headers (name = value; null drops one) instead"
              (messages {
                # replaces the default sites
                services.muelle.static.sites.demo = {
                  repo = "owner/demo";
                  secretFile = "/run/secrets/demo";
                  domain = "demo.test";
                  securityHeaders = "";
                };
              });
        };
        expected = {
          sites = true;
          previewVhost = true;
          securityHeaders = true;
          siteSecurityHeaders = true;
        };
      };

    testRegistry = {
      expr = lib.mapAttrs (_: e: {
        inherit (e)
          kind
          domain
          prodUrl
          capabilities
          ;
        repo = e.ci.repo;
      }) default.services.muelle.registry;
      expected = {
        demo = {
          kind = "static";
          domain = "demo.test";
          prodUrl = "https://demo.test";
          capabilities = [
            "deploy"
            "inventory"
          ];
          repo = "owner/demo";
        };
        prodonly = {
          kind = "static";
          domain = null;
          prodUrl = "https://prodonly.test";
          capabilities = [
            "deploy"
            "inventory"
          ];
          repo = "owner/prodonly";
        };
        pub = {
          kind = "static";
          domain = "pub.test";
          prodUrl = "https://pub.test";
          capabilities = [
            "deploy"
            "inventory"
          ];
          repo = "owner/pub";
        };
      };
    };
    # hooks, credentials, directories and the config JSON only cover deployed sites
    testDeployCapability =
      let
        c = eval {
          services.muelle.registryEntries = [
            {
              name = "blog";
              kind = "other";
              domain = "blog.test";
            }
          ];
        };
      in
      {
        expr = {
          registry = lib.attrNames c.services.muelle.registry;
          settings = lib.attrNames c.services.muelle.settings.sites;
          hooks = lib.attrNames c.services.webhook.hooksTemplated;
          credentials = c.systemd.services.webhook.serviceConfig.LoadCredential;
          dirs = lib.filter (lib.hasPrefix "d /var/www/muelle/") c.systemd.tmpfiles.rules;
        };
        expected = {
          registry = [
            "blog"
            "demo"
            "prodonly"
            "pub"
          ];
          settings = [
            "blog"
            "demo"
            "prodonly"
            "pub"
          ];
          hooks = [
            "demo"
            "prodonly"
            "pub"
          ];
          credentials = [
            "muelle-demo:/run/secrets/demo"
            "muelle-prodonly:/run/secrets/prodonly"
            "muelle-pub:/run/secrets/pub"
          ];
          dirs = [
            "d /var/www/muelle/demo 0755 muelle muelle -"
            "d /var/www/muelle/prodonly 0755 muelle muelle -"
            "d /var/www/muelle/pub 0755 muelle muelle -"
          ];
        };
      };

    # WordPress sites: registered, but not deployed from CI
    testWordpressRegistry =
      let
        c = eval wordpress;
      in
      {
        expr = {
          registry = lib.mapAttrs (_: e: {
            inherit (e)
              kind
              domain
              prodUrl
              capabilities
              ci
              settings
              ;
            helperUser = e.helper.user;
          }) (lib.filterAttrs (_: e: e.kind == "wordpress") c.services.muelle.registry);
          settings = lib.attrNames c.services.muelle.settings.sites;
          hooks = lib.attrNames c.services.webhook.hooksTemplated;
        };
        expected = {
          registry = {
            blog = {
              kind = "wordpress";
              domain = "www.blog.test";
              prodUrl = "https://www.blog.test";
              capabilities = [ "inventory" ];
              ci = null;
              settings = {
                root = "/var/www/wordpress/www.blog.test";
                app_name = "wpblog";
                backup = null;
              };
              helperUser = "wpblog";
            };
            shop = {
              kind = "wordpress";
              domain = "shop.test";
              prodUrl = "https://shop.test";
              capabilities = [ "inventory" ];
              ci = null;
              settings = {
                root = "/var/www/wordpress/shop.test";
                app_name = "wpstore";
                backup = null;
              };
              helperUser = "wpstore";
            };
          };
          settings = [
            "blog"
            "demo"
            "prodonly"
            "pub"
            "shop"
          ];
          hooks = [
            "demo"
            "prodonly"
            "pub"
          ];
        };
      };
    testWordpressDefaults = {
      expr = lib.mapAttrs (_: s: {
        inherit (s)
          appName
          root
          acmeHost
          errorLogFile
          ;
      }) (eval wordpress).services.muelle.wordpress.sites;
      expected = {
        blog = {
          appName = "wpblog";
          root = "/var/www/wordpress/www.blog.test";
          acmeHost = "www.blog.test";
          errorLogFile = "/var/log/nginx/wpblog-error.log";
        };
        shop = {
          appName = "wpstore";
          root = "/var/www/wordpress/shop.test";
          acmeHost = "shop.test";
          errorLogFile = "/var/log/nginx/wpstore-error.log";
        };
      };
    };
    testWordpressMuPlugins =
      let
        c = eval (
          lib.recursiveUpdate wordpress {
            services.muelle.wordpress.sites.shop.imageSizes.disable = [
              "1536x1536"
              "2048x2048"
            ];
            services.muelle.wordpress.sites.blog.hardening.hideUsers = false;
          }
        );
        env = n: c.systemd.services."muelle-wp-mu-plugins-${n}".environment;
        links =
          n: lib.filter (l: l != [ "" ]) (map (lib.splitString " ") (lib.splitString "\n" (env n).LINKS));
        names = n: map lib.head (links n);
        unit = n: c.systemd.services."muelle-wp-mu-plugins-${n}";
        sc = n: (unit n).serviceConfig;
      in
      {
        expr = {
          # shop: both plugins, page cache purged on change (as root, in a step of its own);
          # blog: both off, removed if ours, no page cache to purge
          shop = {
            names = names "wpstore";
            remove = (env "wpstore").REMOVE;
            cache = (env "wpstore").CACHE_DIR;
            user = (sc "wpstore").User;
            purge = map (lib.hasPrefix "+") (sc "wpstore").ExecStartPost;
          };
          blog = {
            names = names "wpblog";
            remove = (env "wpblog").REMOVE;
            user = (sc "wpblog").User;
            purge = (sc "wpblog").ExecStartPost;
          };
          # re-run every hour: a deleted link comes back
          timer = (unit "wpstore").startAt;
          hardeningFile = lib.hasSuffix "-hardening.php" (lib.last (lib.elemAt (links "wpstore") 1));
        };
        expected = {
          shop = {
            names = [
              "muelle-file-mods.php"
              "muelle-hardening.php"
              "muelle-image-sizes.php"
            ];
            remove = "";
            cache = "/var/cache/nginx/wpstore";
            user = "wpstore";
            purge = [ true ];
          };
          # the editors are off by default, even without the other plugins
          blog = {
            names = [ "muelle-file-mods.php" ];
            remove = "muelle-hardening.php muelle-image-sizes.php";
            user = "wpblog";
            purge = [ ];
          };
          timer = [ "hourly" ];
          hardeningFile = true;
        };
      };
    # file edits and mods: on, off, and the defaults
    testWordpressFileMods =
      let
        c = eval (
          lib.recursiveUpdate wordpress {
            services.muelle.wordpress.sites = {
              shop.hardening.disableFileMods = true;
              blog.hardening.disableFileEdit = false;
            };
          }
        );
        env = n: c.systemd.services."muelle-wp-mu-plugins-${n}".environment;
        sites = c.services.muelle.wordpress.sites;
      in
      {
        expr = {
          defaults = lib.mapAttrs (_: s: { inherit (s.hardening) disableFileEdit disableFileMods; }) (
            (eval wordpress).services.muelle.wordpress.sites
          );
          # blog: nothing wanted, so the plugin is removed; shop: wanted
          blogRemove = lib.hasInfix "muelle-file-mods.php" (env "wpblog").REMOVE;
          shopLinked = lib.hasInfix "muelle-file-mods.php" (env "wpstore").LINKS;
          shop = {
            inherit (sites.shop.hardening) disableFileEdit disableFileMods;
          };
        };
        expected = {
          defaults = {
            blog = {
              disableFileEdit = true;
              disableFileMods = false;
            };
            shop = {
              disableFileEdit = true;
              disableFileMods = false;
            };
          };
          blogRemove = true;
          shopLinked = true;
          shop = {
            disableFileEdit = true;
            disableFileMods = true;
          };
        };
      };
    testWordpressVhost =
      let
        c = eval wordpress;
        v = vhosts c;
        has = name: lib.hasInfix name;
      in
      {
        expr = {
          blog = {
            inherit (v."www.blog.test") root useACMEHost forceSSL;
            body = has "client_max_body_size 50M;" v."www.blog.test".extraConfig;
            cache = has "skip_cache" v."www.blog.test".extraConfig;
            # parity with the module it was ported from: no muelle headers
            hsts = has "Strict-Transport-Security" v."www.blog.test".extraConfig;
            php = has "fastcgi_pass php-wpblog;" v."www.blog.test".locations."~ \\.php$".extraConfig;
          };
          shop = {
            body = has "client_max_body_size 400M;" v."shop.test".extraConfig;
            header = has ''add_header X-Content-Type-Options "nosniff" always;'' v."shop.test".extraConfig;
            cache = has "fastcgi_cache_valid 200 30d;" v."shop.test".locations."~ \\.php$".extraConfig;
            purge = lib.attrNames (lib.filterAttrs (n: _: lib.hasInfix "purge" n) v."shop.test".locations);
            # a response that sets a cookie is never cached; purge from IPv6 loopback too
            cookies = !has "Set-Cookie" v."shop.test".locations."~ \\.php$".extraConfig;
            purgeV6 = has ''"::1"'' v."shop.test".locations."/purgeall".extraConfig;
            # images repeat the site's headers (their own add_header hides them) and are not `private`
            images = lib.all (l: has "nosniff" l.extraConfig && !has "private" l.extraConfig) (
              lib.attrValues (lib.filterAttrs (_: l: has "uploads-webpc" l.extraConfig) v."shop.test".locations)
            );
            fonts = lib.any (n: lib.hasInfix "woff2?" n) (lib.attrNames v."shop.test".locations);
            # PHP is denied where WordPress writes and in wp-includes (but for the TinyMCE loader), not in plugins
            denyNames = lib.sort lib.lessThan (
              lib.attrNames (
                lib.filterAttrs (_: l: has "deny all" l.extraConfig && l.priority == 900) v."shop.test".locations
              )
            );
          };
          upstream = lib.attrNames c.services.nginx.upstreams."php-wpblog".servers;
          cachePath = has "keys_zone=wpstore:100m" c.services.nginx.appendHttpConfig;
          modules = map lib.getName c.services.nginx.additionalModules;
        };
        expected = {
          blog = {
            root = "/var/www/wordpress/www.blog.test";
            useACMEHost = "www.blog.test";
            forceSSL = true;
            body = true;
            cache = false;
            hsts = false;
            php = true;
          };
          shop = {
            body = true;
            header = true;
            cache = true;
            cookies = true;
            purgeV6 = true;
            images = true;
            fonts = true;
            denyNames = [
              "~* /(?:uploads|files|cache|upgrade)/.*\\.php$"
              "~* /(wp-config\\.php|readme\\.html|license\\.txt)"
              "~* ^.+\\.(bak|log|old|orig|original|php#|php~|php_bak|save|swo|swp|sql)$"
              "~* ^/wp-includes/(?!js/tinymce/wp-tinymce\\.php$).*\\.php$"
            ];
            purge = [
              "/purgeall"
              "~ ^/purge(/.*)"
            ];
          };
          upstream = [ "unix:/run/phpfpm/wpblog.sock" ];
          cachePath = true;
          modules = [
            "brotli"
            "cache-purge"
            "brotli"
          ];
        };
      };
    # wp-config.php private to the site's user; the pools confined to their site
    testWordpressIsolation =
      let
        c = eval (
          wordpress
          // {
            services.muelle.wordpress.sites = {
              blog.domain = "www.blog.test";
              shop = {
                domain = "shop.test";
                appName = "wpstore";
                hardening.isolation.openBasedir = [ "/srv/fonts" ];
                hardening.isolation.disableFunctions = [
                  "exec"
                  "system"
                ];
              };
              open = {
                domain = "open.test";
                hardening.isolation.enable = false;
              };
              # inside another site's root: not hidden from it, nor it from that site
              nested = {
                domain = "nested.test";
                root = "/var/www/wordpress/shop.test/sub";
              };
            };
            services.mysql.package = pkgs.mariadb;
          }
        );
        pool = name: c.services.phpfpm.pools.${name};
        unit = name: c.systemd.services."phpfpm-${name}".serviceConfig;
      in
      {
        expr = {
          # no tmpfiles rule: it would not cross directories of another owner
          tmpfiles = lib.filter (lib.hasInfix "wp-config.php") c.systemd.tmpfiles.rules;
          config = lib.mapAttrs (_: u: {
            inherit (u.serviceConfig) User Type;
            inherit (u.environment) FILE OWNER;
            daily = u.startAt;
          }) (lib.filterAttrs (n: _: lib.hasPrefix "muelle-wp-config-" n) c.systemd.services);
          socket = {
            "listen.mode" = (pool "wpblog").settings."listen.mode";
            group = (pool "wpblog").settings."listen.group";
          };
          basedir = (pool "wpstore").settings."php_admin_value[open_basedir]";
          blogBasedir = (pool "wpblog").settings."php_admin_value[open_basedir]";
          disabled = (pool "wpstore").phpOptions.disable_functions;
          blogDisabled = (pool "wpblog").phpOptions ? disable_functions;
          fixPathinfo = (pool "wpblog").phpOptions."cgi.fix_pathinfo";
          umask = (unit "wpblog").UMask;
          hidden = {
            blog = (unit "wpblog").InaccessiblePaths;
            shop = (unit "wpstore").InaccessiblePaths;
          };
          openBasedir = (pool "wpopen").settings ? "php_admin_value[open_basedir]";
          openHidden = (unit "wpopen") ? InaccessiblePaths;
        };
        expected = {
          tmpfiles = [ ];
          config =
            lib.mapAttrs
              (_: v: {
                User = v.user;
                Type = "oneshot";
                FILE = "${v.root}/wp-config.php";
                OWNER = v.user;
                daily = [ "daily" ];
              })
              {
                muelle-wp-config-wpblog = {
                  user = "wpblog";
                  root = "/var/www/wordpress/www.blog.test";
                };
                muelle-wp-config-wpnested = {
                  user = "wpnested";
                  root = "/var/www/wordpress/shop.test/sub";
                };
                muelle-wp-config-wpopen = {
                  user = "wpopen";
                  root = "/var/www/wordpress/open.test";
                };
                muelle-wp-config-wpstore = {
                  user = "wpstore";
                  root = "/var/www/wordpress/shop.test";
                };
              };
          socket = {
            "listen.mode" = "0660";
            group = "nginx";
          };
          basedir = "/var/www/wordpress/shop.test:/tmp:/nix/store:/dev/urandom:/srv/fonts";
          blogBasedir = "/var/www/wordpress/www.blog.test:/tmp:/nix/store:/dev/urandom";
          disabled = "exec,system";
          blogDisabled = false;
          fixPathinfo = 0;
          umask = "0022";
          hidden = {
            blog = [
              "-/var/www/wordpress/shop.test/sub"
              "-/var/www/wordpress/open.test"
              "-/var/www/wordpress/shop.test"
            ];
            shop = [
              "-/var/www/wordpress/www.blog.test"
              "-/var/www/wordpress/open.test"
            ];
          };
          openBasedir = false;
          openHidden = false;
        };
      };
    testWordpressStack =
      let
        c = eval wordpress;
        pool = c.services.phpfpm.pools.wpstore;
      in
      {
        expr = {
          pool = {
            inherit (pool) user;
            owner = pool.settings."listen.owner";
            path = pool.phpEnv.PATH == "${pool.phpPackage}/bin";
            upload = pool.phpOptions.upload_max_filesize;
          };
          users = {
            inherit (c.users.users.wpstore) isSystemUser home group;
            groupExists = c.users.groups ? wpstore;
          };
          databases = c.services.mysql.ensureDatabases;
          dbUsers = map (u: u.name) c.services.mysql.ensureUsers;
          mysql = c.services.mysql.enable;
          backup = c.services.mysqlBackup.databases;
          wpCli = lib.any (p: (p.pname or "") == "wp-cli") c.environment.systemPackages;
        };
        expected = {
          pool = {
            user = "wpstore";
            owner = "nginx";
            path = true;
            upload = "400M";
          };
          users = {
            isSystemUser = true;
            home = "/var/www/wordpress/shop.test";
            group = "wpstore";
            groupExists = true;
          };
          databases = [
            "wpblog"
            "wpstore"
          ];
          dbUsers = [
            "wpblog"
            "wpstore"
          ];
          mysql = true;
          backup = [
            "wpblog"
            "wpstore"
          ];
          wpCli = true;
        };
      };
    testWordpressAssertions = {
      expr = failedAssertions {
        services.mysql.package = pkgs.mariadb;
        services.muelle.wordpress.sites = {
          # clashes with the static site of the same name
          demo.domain = "other.test";
          a = {
            domain = "a.test";
            appName = "wpsame";
          };
          b = {
            domain = "b.test";
            appName = "wpsame";
          };
        };
      };
      expected = [
        "services.muelle: site demo is declared more than once (services.muelle.wordpress.sites.demo, services.muelle.static.sites.demo); site names are unique across kinds"
        "services.muelle.wordpress.sites: a, b share the appName wpsame"
      ];
    };

    testSettings = {
      expr = default.services.muelle.settings.sites;
      expected = {
        demo = {
          kind = "static";
          domain = "demo.test";
          prod_url = "https://demo.test";
          capabilities = [
            "deploy"
            "inventory"
          ];
          deploy = {
            repo = "owner/demo";
            envs = [
              "prod"
              "next"
              "preview"
            ];
            public_apex = null;
            preview_ttl_days = 30;
            prod_branches = [ "main" ];
            artifact_url_prefix = "https://api.github.com/repos/owner/demo/";
          };
          helper = null;
        };
        prodonly = {
          kind = "static";
          domain = null;
          prod_url = "https://prodonly.test";
          capabilities = [
            "deploy"
            "inventory"
          ];
          deploy = {
            repo = "owner/prodonly";
            envs = [ "prod" ];
            public_apex = null;
            preview_ttl_days = 30;
            prod_branches = null;
            artifact_url_prefix = "https://api.github.com/repos/owner/prodonly/";
          };
          helper = null;
        };
        pub = {
          kind = "static";
          domain = "pub.test";
          prod_url = "https://pub.test";
          capabilities = [
            "deploy"
            "inventory"
          ];
          deploy = {
            repo = "owner/pub";
            envs = [
              "prod"
              "next"
              "preview"
            ];
            public_apex = "pub.test";
            preview_ttl_days = 30;
            prod_branches = [ "main" ];
            artifact_url_prefix = "https://api.github.com/repos/owner/pub/";
          };
          helper = null;
        };
      };
    };

    testWordpressSettings = {
      expr = (eval wordpress).services.muelle.settings.sites.shop;
      expected = {
        kind = "wordpress";
        domain = "shop.test";
        prod_url = "https://shop.test";
        capabilities = [ "inventory" ];
        deploy = null;
        helper = {
          user = "wpstore";
          socket = "/run/muelle/site/shop.sock";
        };
        root = "/var/www/wordpress/shop.test";
        app_name = "wpstore";
        backup = null;
      };
    };

    # backups are off until a destination is declared: nothing else changes
    testBackupsOffByDefault =
      let
        c = eval wordpress;
      in
      {
        expr = {
          json = c.services.muelle.settings.backups;
          capabilities = c.services.muelle.registry.shop.capabilities;
          writePaths = c.services.muelle.registry.shop.helper.writePaths;
          units = lib.filter (lib.hasPrefix "muelle-backup") (lib.attrNames c.systemd.services);
          user = c.users.users ? muelle-backup;
        };
        expected = {
          json = null;
          capabilities = [ "inventory" ];
          writePaths = [ ];
          units = [ ];
          user = false;
        };
      };

    testBackupsOn =
      let
        c = eval (
          lib.recursiveUpdate wordpress {
            services.muelle.backups.destinations.nas = {
              repo = "ssh://u@nas.test/./r";
              sshKeyFile = "/run/secrets/key";
            };
            services.muelle.wordpress.backup.excludes = [
              "wp-content/extra"
              "wp-content/cache"
            ];
            services.muelle.wordpress.sites.shop.backup.excludes = [ "wp-content/mine" ];
            services.muelle.wordpress.sites.blog.backup.enable = false;
          }
        );
        shop = c.services.muelle.settings.sites.shop;
      in
      {
        expr = {
          capabilities = c.services.muelle.registry.shop.capabilities;
          blog = c.services.muelle.settings.sites.blog.backup;
          mode = shop.backup.maintenance_mode;
          dump_dir = shop.backup.dump_dir;
          excludes = shop.backup.excludes;
          writePaths = c.services.muelle.registry.shop.helper.writePaths;
          shopWhich = lib.any (
            p: lib.hasPrefix "which" p.name
          ) c.services.muelle.registry.shop.helper.packages;
          blogWhich = lib.any (
            p: lib.hasPrefix "which" p.name
          ) c.services.muelle.registry.blog.helper.packages;
          json = c.services.muelle.settings.backups;
          units = lib.filter (lib.hasPrefix "muelle-backup") (lib.attrNames c.systemd.services);
          groups = c.users.users.muelle-backup.extraGroups;
          credentials = c.systemd.services.muelle-backup.serviceConfig.LoadCredential;
        };
        expected = {
          capabilities = [
            "inventory"
            "backup"
          ];
          blog = null;
          mode = "dump";
          dump_dir = "/var/lib/muelle-backup-dumps/shop";
          excludes = (eval wordpress).services.muelle.wordpress.backup.defaultExcludes ++ [
            "wp-content/extra"
            "wp-content/mine"
          ];
          writePaths = [
            "/var/www/wordpress/shop.test"
            "/var/lib/muelle-backup-dumps/shop"
          ];
          shopWhich = true;
          blogWhich = false;
          json = {
            destinations.nas = {
              repo = "ssh://u@nas.test/./r";
              prune = "host";
              passphrase = false;
              ssh_key = true;
            };
            retention = {
              within = "1d";
              daily = 7;
              weekly = 4;
              monthly = 12;
              yearly = 0;
            };
            stale_after_hours = 36;
            compact_every_days = 7;
          };
          units = [
            "muelle-backup"
            "muelle-backup-orphan@"
            "muelle-backup@"
            "muelle-backups-inventory"
          ];
          groups = [ "muelle-site" ];
          credentials = [ "key-nas:/run/secrets/key" ];
        };
      };

    # a switch restarts a changed one-shot unit and waits for it to end: an
    # inventory takes minutes and a backup hours, and a run in progress dies
    testOneshotsAreNotRestartedBySwitch =
      let
        c = eval (
          lib.recursiveUpdate wordpress {
            services.muelle.backups.destinations.nas = {
              repo = "ssh://u@nas.test/./r";
              sshKeyFile = "/run/secrets/key";
            };
          }
        );
        units = [
          "muelle-prune"
          "muelle-index"
          "muelle-inventory"
          "muelle-backup"
          "muelle-backup@"
          "muelle-backup-orphan@"
          "muelle-backups-inventory"
        ];
      in
      {
        expr = lib.genAttrs units (n: c.systemd.services.${n}.restartIfChanged);
        expected = lib.genAttrs units (_: false);
      };
    testBackupsNeedASite = {
      expr = failedAssertions {
        services.muelle.backups.destinations.nas.repo = "/r";
      };
      expected = [
        "services.muelle.backups.destinations is set but no site has backups (services.muelle.wordpress.sites.<name>.backup.enable)"
      ];
    };

    # registerMysqlBackup is deprecated: it warns only where it has an effect
    testRegisterMysqlBackup =
      let
        warns = c: lib.any (lib.hasInfix "registerMysqlBackup") c.warnings;
        databases = c: c.services.mysqlBackup.databases;
      in
      {
        expr = {
          registered = databases (eval wordpress);
          optedOut = databases (
            eval (
              lib.recursiveUpdate wordpress {
                services.muelle.wordpress.registerMysqlBackup = false;
              }
            )
          );
          warnsWithMysqlBackup = warns (
            eval (
              lib.recursiveUpdate wordpress {
                services.mysqlBackup.enable = true;
              }
            )
          );
          silentWithout = warns (eval wordpress);
          silentOptedOut = warns (
            eval (
              lib.recursiveUpdate wordpress {
                services.mysqlBackup.enable = true;
                services.muelle.wordpress.registerMysqlBackup = false;
              }
            )
          );
        };
        expected = {
          registered = [
            "wpblog"
            "wpstore"
          ];
          optedOut = [ ];
          warnsWithMysqlBackup = true;
          silentWithout = false;
          silentOptedOut = false;
        };
      };

    testHelperUnits =
      let
        c = eval (
          lib.recursiveUpdate wordpress {
            services.muelle.siteHelper.memoryMax = "256M";
          }
        );
        socket = c.systemd.sockets.muelle-site-shop;
        service = c.systemd.services."muelle-site-shop@";
      in
      {
        expr = {
          sockets = lib.filter (lib.hasPrefix "muelle-site-") (lib.attrNames c.systemd.sockets);
          inherit (socket) wantedBy;
          inherit (socket.socketConfig)
            ListenStream
            Accept
            SocketGroup
            SocketMode
            MaxConnections
            ;
          inherit (service.serviceConfig)
            User
            MemoryMax
            CPUQuota
            RuntimeMaxSec
            StandardInput
            StandardOutput
            ProtectSystem
            NoNewPrivileges
            ;
          exec = lib.hasSuffix "/bin/muelle-site-helper shop" service.serviceConfig.ExecStart;
          wpCli = lib.any (p: lib.hasPrefix "wp-cli" p.name) service.path;
          cacheDir = service.environment.WP_CLI_CACHE_DIR;
          # the helper sockets have a group of their own: muelle and the backup user, not the muelle group
          muelleGroups = c.users.users.muelle.extraGroups;
          siteGroup = c.users.groups ? muelle-site;
        };
        expected = {
          sockets = [
            "muelle-site-blog"
            "muelle-site-shop"
          ];
          wantedBy = [ "sockets.target" ];
          ListenStream = "/run/muelle/site/shop.sock";
          Accept = true;
          SocketGroup = "muelle-site";
          SocketMode = "0660";
          MaxConnections = 4;
          User = "wpstore";
          MemoryMax = "256M";
          CPUQuota = "50%";
          RuntimeMaxSec = 150;
          StandardInput = "socket";
          StandardOutput = "socket";
          ProtectSystem = "strict";
          NoNewPrivileges = true;
          exec = true;
          wpCli = true;
          cacheDir = "/tmp/wp-cli-cache";
          muelleGroups = [ "muelle-site" ];
          siteGroup = true;
        };
      };
    # the dump of a backed-up site has its own limit; the helper enforces each, systemd backs them up
    testHelperTimeouts =
      let
        on = {
          services.muelle.backups.destinations.nas.repo = "/r";
          services.muelle.wordpress.sites.blog.backup.enable = false;
        };
        c = eval (lib.recursiveUpdate wordpress on);
        units = c.systemd.services;
      in
      {
        expr = {
          json = c.services.muelle.settings.site_helper;
          backedUp = units."muelle-site-shop@".serviceConfig.RuntimeMaxSec;
          notBackedUp = units."muelle-site-blog@".serviceConfig.RuntimeMaxSec;
          custom =
            (eval (
              lib.recursiveUpdate (lib.recursiveUpdate wordpress on) {
                services.muelle.siteHelper = {
                  timeoutSec = 10;
                  dumpTimeoutSec = 100;
                };
              }
            )).systemd.services."muelle-site-shop@".serviceConfig.RuntimeMaxSec;
          dumpBelowTimeout = failedAssertions (
            lib.recursiveUpdate wordpress {
              services.muelle.siteHelper = {
                timeoutSec = 200;
                dumpTimeoutSec = 100;
              };
            }
          );
        };
        expected = {
          json = {
            timeout_sec = 120;
            dump_timeout_sec = 3600;
          };
          backedUp = 3630;
          notBackedUp = 150;
          custom = 130;
          dumpBelowTimeout = [
            "services.muelle.siteHelper.dumpTimeoutSec (100) must be at least timeoutSec (200)."
          ];
        };
      };
    testIndexTimer = {
      expr = {
        timer = default.systemd.timers.muelle-index.timerConfig.OnCalendar;
        exec = lib.hasSuffix "/bin/muelle index" default.systemd.services.muelle-index.serviceConfig.ExecStart;
      };
      expected = {
        timer = "hourly";
        exec = true;
      };
    };
    # static sites have no helper; the timer still runs for them (it drops what is no longer cached)
    testInventoryTimer = {
      expr = {
        helpers = lib.filter (lib.hasPrefix "muelle-site-") (lib.attrNames default.systemd.sockets);
        timer = default.systemd.timers.muelle-inventory.timerConfig.OnCalendar;
        exec = lib.hasSuffix "/bin/muelle inventory --refresh --quiet" default.systemd.services.muelle-inventory.serviceConfig.ExecStart;
        dir = lib.elem "d /var/lib/muelle/inventory 0750 muelle muelle -" default.systemd.tmpfiles.rules;
      };
      expected = {
        helpers = [ ];
        timer = "daily";
        exec = true;
        dir = true;
      };
    };

    testCliInstalled = {
      expr = lib.any (
        p: p.name == "muelle" && p.meta.priority or 5 < 5
      ) default.environment.systemPackages;
      expected = true;
    };

    testVhostNames = {
      expr = lib.filter (n: n != "localhost") (lib.attrNames (vhosts default));
      expected = [
        "demo.test"
        "muelle-apex-demo"
        "muelle-apex-pub"
        "muelle-preview-demo"
        "muelle-preview-pub"
        "muelle.test"
        "pub.test"
      ];
    };
    testProdVhost = {
      expr = {
        inherit ((vhosts default)."demo.test") root useACMEHost forceSSL;
      };
      expected = {
        root = "/var/www/muelle/demo/prod/current";
        useACMEHost = "demo.test";
        forceSSL = true;
      };
    };
    testPreviewVhost = {
      expr = {
        inherit ((vhosts default)."muelle-preview-demo") serverName root useACMEHost;
      };
      expected = {
        serverName = ''"~^(?!prod-)(?<muelle_slot>[a-z0-9]+)-demo\.muelle\.test$"'';
        root = "/var/www/muelle/demo/$muelle_slot/current";
        useACMEHost = "muelle.test";
      };
    };
    testRedirectVhost = {
      expr = {
        inherit ((vhosts default)."muelle-apex-demo") serverName root useACMEHost;
        return = (vhosts default)."muelle-apex-demo".locations."/".return;
      };
      expected = {
        serverName = ''"~^(?<muelle_slot>next|[0-9a-f]{8})\.demo\.test$"'';
        root = null;
        useACMEHost = "demo.test";
        return = "302 https://$muelle_slot-demo.muelle.test$request_uri";
      };
    };
    # served on the apex, and gateVhost stays off it
    testPublicVhost =
      let
        v = vhosts (eval {
          services.muelle.gateVhost.basicAuthFile = "/run/htpasswd";
        });
      in
      {
        expr = {
          inherit (v."muelle-apex-pub")
            serverName
            root
            useACMEHost
            basicAuthFile
            ;
          locations = lib.attrNames v."muelle-apex-pub".locations;
          noindex = lib.hasInfix "X-Robots-Tag" v."muelle-apex-pub".extraConfig;
          gated = v."muelle-preview-pub".basicAuthFile;
        };
        expected = {
          serverName = ''"~^(?<muelle_slot>next|[0-9a-f]{8})\.pub\.test$"'';
          root = "/var/www/muelle/pub/$muelle_slot/current";
          useACMEHost = "pub.test";
          basicAuthFile = null;
          locations = [ ];
          noindex = true;
          gated = "/run/htpasswd";
        };
      };

    # publicPreviewVhost reaches the public apex vhost and nothing else
    testPublicPreviewVhost =
      let
        # replaces the default sites, so both are spelled out
        v = vhosts (eval {
          services.muelle.static.sites = {
            pub = {
              repo = "owner/pub";
              secretFile = "/run/secrets/pub";
              domain = "pub.test";
              previewApex = "pub.test";
              publicPreviews = true;
              publicPreviewVhost = {
                extraConfig = "error_page 404 /404.html;";
                locations."/x".return = "200 x";
              };
            };
            demo = {
              repo = "owner/demo";
              secretFile = "/run/secrets/demo";
              domain = "demo.test";
              previewApex = "demo.test";
              publicPreviewVhost.extraConfig = "error_page 404 /404.html;";
            };
          };
        });
        has404 = name: lib.hasInfix "error_page 404" v.${name}.extraConfig;
      in
      {
        expr = {
          pub = has404 "muelle-apex-pub";
          pubKeepsOwn = lib.hasInfix "X-Robots-Tag" v."muelle-apex-pub".extraConfig;
          pubLocations = lib.attrNames v."muelle-apex-pub".locations;
          pubPreview = has404 "muelle-preview-pub";
          # demo's apex only redirects: not public, so not merged
          demo = has404 "muelle-apex-demo";
          demoProd = has404 "demo.test";
        };
        expected = {
          pub = true;
          pubKeepsOwn = true;
          pubLocations = [ "/x" ];
          pubPreview = false;
          demo = false;
          demoProd = false;
        };
      };

    # gateVhost, static.sites.<name>.previewVhost and indexVhost deep-merge
    # with each other and with muelle's own definitions
    testVhostMerge =
      let
        v = vhosts (eval {
          services.muelle.gateVhost = {
            basicAuthFile = "/run/htpasswd";
            locations."/a".return = "200 a";
          };
          services.muelle.gateVhost.locations."/a".extraConfig = "# second definition";
          services.muelle.static.sites.demo.previewVhost.locations."/b".return = "200 b";
          services.muelle.indexVhost.locations."/".extraConfig = "# gate";
        });
      in
      {
        expr = {
          preview = {
            inherit (v."muelle-preview-demo") basicAuthFile forceSSL;
            locations = lib.mapAttrs (_: l: {
              inherit (l) return extraConfig;
            }) v."muelle-preview-demo".locations;
          };
          index = {
            inherit (v."muelle.test") basicAuthFile forceSSL;
            locations = lib.attrNames v."muelle.test".locations;
            gate = v."muelle.test".locations."/".extraConfig;
          };
        };
        expected = {
          preview = {
            basicAuthFile = "/run/htpasswd";
            forceSSL = true;
            locations = {
              "/a" = {
                return = "200 a";
                extraConfig = "# second definition";
              };
              "/b" = {
                return = "200 b";
                extraConfig = "";
              };
            };
          };
          index = {
            basicAuthFile = "/run/htpasswd";
            forceSSL = true;
            locations = [
              "/"
              "/a"
              "/hooks/"
              "~ ^/status/(?<muelle_id>[A-Za-z0-9-]+)$"
            ];
            gate = "# gate";
          };
        };
      };
    # vhost modules are type-checked against nginx's vhost options
    testVhostTypeChecked = {
      expr =
        (builtins.tryEval
          (vhosts (eval {
            services.muelle.gateVhost.notAnOption = true;
          }))."muelle-preview-demo".root
        ).success;
      expected = false;
    };

    testSecurityHeaders = {
      expr = map (v: lib.hasInfix "Strict-Transport-Security" v.extraConfig) (muelleVhosts default);
      expected = [
        true
        true
        true
        true
        true
      ];
    };
    testSecurityHeadersOff = {
      expr = map (v: lib.hasInfix "Strict-Transport-Security" v.extraConfig) (
        muelleVhosts (eval {
          services.muelle.headers.Strict-Transport-Security = null;
        })
      );
      expected = [
        false
        false
        false
        false
        false
      ];
    };
    # five headers by default on every vhost, the listing's CSP replaced
    testDefaultHeaders = {
      expr = map (
        v:
        map (h: lib.hasInfix "add_header ${h} " v.extraConfig) [
          "Strict-Transport-Security"
          "X-Content-Type-Options"
          "Referrer-Policy"
          "X-Frame-Options"
          "Content-Security-Policy"
        ]
      ) (muelleVhosts default);
      expected = lib.replicate 5 (lib.replicate 5 true);
    };
    testListingHeaders = {
      expr =
        let
          c = (vhosts default)."muelle.test".extraConfig;
        in
        {
          csp = lib.length (lib.splitString "Content-Security-Policy" c) - 1;
          strict = lib.hasInfix "default-src 'none'" c;
          referrer = lib.hasInfix ''Referrer-Policy "no-referrer"'' c;
        };
      expected = {
        csp = 1;
        strict = true;
        referrer = true;
      };
    };
    # global and per-site overrides, header by header
    testHeadersOverride =
      let
        v = vhosts (eval {
          services.muelle.headers.Referrer-Policy = "no-referrer";
          services.muelle.static.sites = {
            demo = {
              repo = "owner/demo";
              secretFile = "/run/secrets/demo";
              domain = "demo.test";
              headers = {
                X-Frame-Options = null;
                Content-Security-Policy = ''frame-ancestors "https://a.test"'';
                X-Extra = "1";
              };
            };
            other = {
              repo = "owner/other";
              secretFile = "/run/secrets/other";
              domain = "other.test";
            };
          };
        });
        has = name: h: lib.hasInfix "add_header ${h} " v.${name}.extraConfig;
      in
      {
        expr = {
          demo = map (has "demo.test") [
            "X-Frame-Options"
            "X-Extra"
            "Strict-Transport-Security"
          ];
          demoReferrer = lib.hasInfix ''Referrer-Policy "no-referrer"'' v."demo.test".extraConfig;
          escaped = lib.hasInfix ''"frame-ancestors \"https://a.test\""'' v."demo.test".extraConfig;
          other = map (has "other.test") [
            "X-Frame-Options"
            "X-Extra"
          ];
        };
        expected = {
          demo = [
            false
            true
            true
          ];
          demoReferrer = true;
          escaped = true;
          other = [
            true
            false
          ];
        };
      };
    testImmutablePaths =
      let
        c = eval {
          services.muelle.static.sites = {
            demo = {
              repo = "owner/demo";
              secretFile = "/run/secrets/demo";
              domain = "demo.test";
              previewApex = "demo.test";
              immutablePaths = [
                "/_astro/"
                "/a.b/"
              ];
            };
            pub = {
              repo = "owner/pub";
              secretFile = "/run/secrets/pub";
              domain = "pub.test";
              previewApex = "pub.test";
              publicPreviews = true;
              immutablePaths = [ "/assets/" ];
            };
            plain = {
              repo = "owner/plain";
              secretFile = "/run/secrets/plain";
              domain = "plain.test";
            };
          };
        };
        v = vhosts c;
        cached = name: lib.hasInfix "add_header Cache-Control $muelle_immutable_" v.${name}.extraConfig;
      in
      {
        expr = {
          vhosts = map cached [
            "demo.test"
            "muelle-preview-demo"
            "muelle-apex-demo"
            "pub.test"
            "muelle-apex-pub"
            "plain.test"
          ];
          map = lib.hasInfix ''"~^/a\.b/" "public, max-age=31536000, immutable";'' c.services.nginx.appendHttpConfig;
          maps =
            lib.length (lib.splitString "map $uri $muelle_immutable_" c.services.nginx.appendHttpConfig) - 1;
        };
        expected = {
          # demo's apex only redirects
          vhosts = [
            true
            true
            false
            true
            true
            false
          ];
          map = true;
          maps = 2;
        };
      };

    # no agent and no executors until asked for: nothing else changes
    testExecutorsOffByDefault = {
      expr =
        let
          c = default;
        in
        {
          executors = c.services.muelle.settings.executors;
          agent = c.services.muelle.settings.agent;
          unit = c.systemd.services ? muelle-agent;
        };
      expected = {
        executors = { };
        agent = null;
        unit = false;
      };
    };

    testAgentOnThisHost =
      let
        c = eval { services.muelle.agent.enable = true; };
        unit = c.systemd.services.muelle-agent;
      in
      {
        expr = {
          local = c.services.muelle.settings.executors.local;
          agent = c.services.muelle.settings.agent;
          user = unit.serviceConfig.User;
          caps = unit.serviceConfig.CapabilityBoundingSet;
          failed = failedAssertions { services.muelle.agent.enable = true; };
        };
        expected = {
          local = {
            socket = "/run/muelle/agent.sock";
            address = null;
            cert = null;
            key = null;
            server_cert = null;
            insecure = false;
          };
          agent = {
            jobs_dir = "/var/lib/muelle-agent/jobs";
            socket = "/run/muelle/agent.sock";
            listen = null;
            workers = 4;
            cert = null;
            key = null;
            client_cert = null;
            insecure = false;
            max_skew = 300;
          };
          user = "muelle";
          caps = "";
          failed = [ ];
        };
      };

    testAgentListenNeedsCertificates = {
      expr = failedAssertions {
        services.muelle.agent = {
          enable = true;
          listen = "0.0.0.0:8443";
        };
      };
      expected = [
        "services.muelle.agent.listen needs certFile, keyFile and clientCertFile (or insecureTransport)"
      ];
    };

    testExecutorNeedsOneTarget = {
      expr = failedAssertions {
        services.muelle.agent.enable = true;
        services.muelle.executors.both = {
          socket = "/s";
          address = "h:1";
          insecureTransport = true;
        };
        services.muelle.executors.none = { };
      };
      expected = [
        "services.muelle.executors.both: set exactly one of socket and address"
        "services.muelle.executors.none: set exactly one of socket and address"
      ];
    };

    testRemoteExecutorNeedsCertificates = {
      expr = failedAssertions {
        services.muelle.agent.enable = true;
        services.muelle.executors.far.address = "agent.test:8443";
      };
      expected = [
        "services.muelle.executors.far: address needs certFile, keyFile and serverCertFile (or insecureTransport)"
      ];
    };

    # a main host without a local agent still refuses a bad executor
    testExecutorAssertionsWithoutAgent = {
      expr = failedAssertions {
        services.muelle.executors.both = {
          socket = "/s";
          address = "h:1";
          insecureTransport = true;
        };
        services.muelle.executors.far.address = "agent.test:8443";
      };
      expected = [
        "services.muelle.executors.both: set exactly one of socket and address"
        "services.muelle.executors.far: address needs certFile, keyFile and serverCertFile (or insecureTransport)"
      ];
    };

    testHyphenatedDomainGivesAValidAppName = {
      expr =
        let
          c = eval {
            services.mysql.package = pkgs.mariadb;
            services.muelle.wordpress.sites.myshop.domain = "my-shop.test";
          };
        in
        {
          app = c.services.muelle.wordpress.sites.myshop.appName;
          dbs = c.services.mysql.ensureDatabases;
          failed = map (a: a.message) (
            lib.filter (a: !a.assertion && lib.hasPrefix "services.muelle" a.message) c.assertions
          );
        };
      expected = {
        app = "wpmy_shop";
        dbs = [ "wpmy_shop" ];
        failed = [ ];
      };
    };

    testAppNameWithAHyphenIsRefused = {
      expr =
        (builtins.tryEval (
          (eval {
            services.muelle.wordpress.sites.a = {
              domain = "a.test";
              appName = "wp-a";
            };
          }).services.muelle.wordpress.sites.a.appName
        )).success;
      expected = false;
    };

    testReservedAppNameIsRefused = {
      expr = failedAssertions {
        services.mysql.package = pkgs.mariadb;
        services.muelle.wordpress.sites.blog = {
          domain = "blog.test";
          appName = "muelle";
        };
      };
      expected = [
        "services.muelle.wordpress.sites.blog: appName muelle is the account of a service (root, nobody, nginx, mysql, muelle); choose another"
      ];
    };

    testStaticDomainNeedsACertificate = {
      expr = failedAssertions {
        services.muelle.static.sites = lib.mkForce {
          demo = {
            repo = "owner/demo";
            secretFile = "/s";
            domain = "demo.test";
            acmeHost = null;
          };
        };
      };
      expected = [
        "services.muelle.static.sites.demo: acmeHost cannot be null when domain is set (the vhost is HTTPS only)"
      ];
    };

    testStaticDomainEqualToTheHostDomainIsRefused = {
      expr = failedAssertions {
        services.muelle.static.sites = lib.mkForce {
          demo = {
            repo = "owner/demo";
            secretFile = "/s";
            domain = "muelle.test";
            previewApex = "muelle.test";
          };
        };
      };
      expected = [
        "services.muelle.static.sites.demo: domain cannot be the muelle domain muelle.test, its vhost would merge with the host's"
        "services.muelle.static.sites.demo: previewApex cannot be the muelle domain muelle.test"
      ];
    };

    testPendingPayloadsExpire = {
      expr = lib.elem "d /var/lib/muelle/pending 0700 muelle muelle 1d" default.systemd.tmpfiles.rules;
      expected = true;
    };

    # previews are off until asked for: no units, no vhost, no config section
    testPreviewsOffByDefault = {
      expr =
        let
          c = eval (lib.recursiveUpdate wordpress { services.muelle.agent.enable = true; });
        in
        {
          settings = c.services.muelle.settings.previews;
          vhost = c.services.nginx.virtualHosts ? muelle-previews;
          units = lib.filter (lib.hasPrefix "muelle-preview") (lib.attrNames c.systemd.services);
        };
      expected = {
        settings = null;
        vhost = false;
        units = [ ];
      };
    };

    # an executor host runs the agent and the previews without being a muelle host: no
    # domain, no vhosts, no webhook
    testExecutorOnlyHost =
      let
        bare =
          (nixosSystem {
            modules = [
              muelleModule
              {
                nixpkgs.hostPlatform = pkgs.stdenv.hostPlatform.system;
                system.stateVersion = "26.11";
                services.muelle = {
                  agent = {
                    enable = true;
                    previews.enable = true;
                  };
                  backups.destinations.local.repo = "/srv/borg/repo";
                };
              }
            ];
          }).config;
      in
      {
        expr = {
          failed = map (a: a.message) (
            lib.filter (a: !a.assertion && lib.hasPrefix "services.muelle" a.message) bare.assertions
          );
          agent = bare.systemd.services ? muelle-agent;
          units = bare.systemd.services ? "muelle-preview-web@";
          users =
            bare.users.users ? muelle && bare.users.users ? muelle-backup && bare.users.users ? muelle-preview;
          # nothing of the deploy receiver
          noWebhook = !(bare.systemd.services ? webhook);
          noVhosts = bare.services.nginx.virtualHosts == { };
          domain = bare.services.muelle.settings.domain;
          cli = lib.any (p: p.name == "muelle") bare.environment.systemPackages;
        };
        expected = {
          failed = [ ];
          agent = true;
          units = true;
          users = true;
          noWebhook = true;
          noVhosts = true;
          domain = "";
          cli = true;
        };
      };

    # serving previews is the main host's job: it needs the muelle host
    testPreviewsNeedTheMainHost =
      let
        msgs =
          (nixosSystem {
            modules = [
              muelleModule
              {
                nixpkgs.hostPlatform = pkgs.stdenv.hostPlatform.system;
                system.stateVersion = "26.11";
                services.muelle.previews.enable = true;
              }
            ];
          }).config.assertions;
      in
      {
        expr = map (a: a.message) (
          lib.filter (
            a: !a.assertion && lib.hasPrefix "services.muelle.previews needs services.muelle.enable" a.message
          ) msgs
        );
        expected = [ "services.muelle.previews needs services.muelle.enable: it serves the previews" ];
      };

    testPreviewsOnOneHost =
      let
        c = eval (
          lib.recursiveUpdate wordpress {
            services.muelle.backups.destinations.nas = {
              repo = "ssh://u@nas.test/./r";
              passphraseFile = "/run/secrets/pass";
              sshKeyFile = "/run/secrets/key";
            };
            services.muelle.agent.enable = true;
            services.muelle.agent.previews.enable = true;
            services.muelle.previews.enable = true;
            services.nginx.enable = true;
          }
        );
        svc = n: c.systemd.services."muelle-preview-${n}@".serviceConfig;
        unit = n: c.systemd.services."muelle-preview-${n}@";
        vhost = c.services.nginx.virtualHosts.muelle-previews;
        loc = vhost.locations."/";
        pv = c.services.muelle.settings.previews;
      in
      {
        expr = {
          failed = failedAssertions { };
          settings = {
            inherit (pv)
              executor
              scratch_dir
              run_dir
              socket
              user
              web_group
              default_ttl
              max_ttl
              max_previews
              ;
            programs = lib.all (p: lib.hasPrefix "/nix/store/" p) [
              pv.mariadb
              pv.php
              pv.php_ini
              pv.nginx
            ];
          };
          # the archive is mounted by the backup identity, with only what mounting needs
          store = {
            inherit (svc "store")
              User
              CapabilityBoundingSet
              AmbientCapabilities
              ;
            credentials = svc "store" ? LoadCredential && lib.length (svc "store").LoadCredential == 2;
            sandboxed = svc "store" ? ProtectSystem || svc "store" ? PrivateTmp;
            unmounts = lib.hasSuffix "umount -l /var/lib/muelle-preview/%i/mnt" (svc "store").ExecStopPost;
          };
          overlaySandboxed = svc "overlay" ? ProtectSystem || svc "overlay" ? PrivateTmp;
          # what runs the site's code has no network and no other address family than unix
          php = {
            inherit (svc "php")
              User
              PrivateNetwork
              RestrictAddressFamilies
              CapabilityBoundingSet
              ;
          };
          noNetwork = lib.all (n: (svc n).PrivateNetwork) [
            "db"
            "import"
            "php"
            "web"
          ];
          neverRestarted = lib.all (n: !(unit n).restartIfChanged && !(unit n).stopIfChanged) [
            "store"
            "overlay"
            "db"
            "import"
            "php"
            "web"
          ];
          target = c.systemd.targets."muelle-preview@".requires;
          helper = {
            socket = c.systemd.sockets.muelle-preview-helper.socketConfig;
            service = c.systemd.services."muelle-preview-helper@".serviceConfig.StandardInput;
          };
          sweep = c.systemd.timers.muelle-preview-sweep.timerConfig.OnUnitActiveSec;
          vhost = {
            serverName = vhost.serverName;
            proxy = loc.proxyPass;
            https = vhost.forceSSL;
            banner = lib.hasInfix "sub_filter '</body>'" loc.extraConfig;
            origin = lib.hasInfix "sub_filter '//$upstream_http_x_muelle_origin' '//$host'" loc.extraConfig;
            csp = lib.hasInfix "proxy_hide_header Content-Security-Policy;" loc.extraConfig;
            identity = lib.hasInfix ''proxy_set_header Accept-Encoding "";'' loc.extraConfig;
            noindex = lib.hasInfix "noindex" loc.extraConfig;
            bannerLocation = vhost.locations ? "= /__muelle/banner.js";
          };
          users = {
            preview = c.users.users.muelle-preview.isSystemUser;
          };
          tmpfiles = lib.filter (lib.hasInfix "muelle-preview") c.systemd.tmpfiles.rules;
        };
        expected = {
          failed = [ ];
          settings = {
            executor = "local";
            scratch_dir = "/var/lib/muelle-preview";
            run_dir = "/run/muelle/preview";
            socket = "/run/muelle/preview.sock";
            user = "muelle-preview";
            web_group = "nginx";
            default_ttl = 3600;
            max_ttl = 86400;
            max_previews = 3;
            programs = true;
          };
          store = {
            User = "muelle-backup";
            CapabilityBoundingSet = [ "CAP_SYS_ADMIN" ];
            AmbientCapabilities = [ "CAP_SYS_ADMIN" ];
            credentials = true;
            sandboxed = false;
            unmounts = true;
          };
          overlaySandboxed = false;
          php = {
            User = "muelle-preview";
            PrivateNetwork = true;
            RestrictAddressFamilies = [ "AF_UNIX" ];
            CapabilityBoundingSet = "";
          };
          noNetwork = true;
          neverRestarted = true;
          target = [
            "muelle-preview-store@%i.service"
            "muelle-preview-overlay@%i.service"
            "muelle-preview-db@%i.service"
            "muelle-preview-import@%i.service"
            "muelle-preview-php@%i.service"
            "muelle-preview-web@%i.service"
          ];
          helper = {
            socket = {
              ListenStream = "/run/muelle/preview.sock";
              Accept = true;
              SocketUser = "root";
              SocketGroup = "muelle";
              SocketMode = "0660";
              MaxConnections = 4;
            };
            service = "socket";
          };
          sweep = "1min";
          vhost = {
            serverName = ''"~^(?<muelle_label>[a-z0-9]+(-[a-z0-9]+)*-[0-9a-f]{6})\.muelle\.test$"'';
            proxy = "http://unix:/run/muelle/preview/$muelle_label/web.sock:";
            https = true;
            banner = true;
            origin = true;
            csp = true;
            identity = true;
            noindex = true;
            bannerLocation = true;
          };
          users.preview = true;
          tmpfiles = [
            "d /var/lib/muelle-preview 0755 root root -"
            "d /var/lib/muelle-preview/records 0755 root root -"
          ];
        };
      };

    testPreviewAssertions = {
      expr =
        let
          bad = lib.recursiveUpdate wordpress {
            services.muelle.previews.enable = true;
            services.muelle.previews.executor = "far";
            services.muelle.executors.far = {
              address = "agent.test:8443";
              insecureTransport = true;
            };
            services.muelle.agent.previews.enable = true;
          };
        in
        lib.sort (a: b: a < b) (failedAssertions bad);
      expected = [
        "services.muelle.agent.previews needs services.muelle.agent.enable"
        "services.muelle.agent.previews needs services.muelle.backups.destinations: it mounts archives"
        "services.muelle.executors.far.dataAddress is required to serve its previews"
        "services.muelle.previews needs services.muelle.backups.destinations"
      ];
    };

    testPreviewsOnAnotherHost =
      let
        main = eval (
          lib.recursiveUpdate wordpress {
            services.muelle.backups.destinations.nas.repo = "/r";
            services.muelle.previews.enable = true;
            services.muelle.previews.executor = "far";
            services.muelle.executors.far = {
              address = "agent.test:8443";
              dataAddress = "agent.test:8444";
              certFile = "/run/keys/main.crt";
              keyFile = "/run/keys/main.key";
              serverCertFile = "/run/keys/agent.crt";
            };
          }
        );
        agent = eval {
          services.muelle.backups.destinations.nas.repo = "/r";
          services.muelle.agent = {
            enable = true;
            listen = "0.0.0.0:8443";
            certFile = "/run/keys/agent.crt";
            keyFile = "/run/keys/agent.key";
            clientCertFile = "/run/keys/main.crt";
            previews = {
              enable = true;
              dataListen = "0.0.0.0:8444";
            };
          };
          services.nginx.enable = true;
        };
        loc = main.services.nginx.virtualHosts.muelle-previews.locations."/";
        data = agent.services.nginx.virtualHosts.muelle-previews-data;
      in
      {
        expr = {
          mainFailed = lib.filter (m: !(lib.hasInfix "no site has backups" m)) (
            map (a: a.message) (
              lib.filter (a: !a.assertion && lib.hasPrefix "services.muelle" a.message) main.assertions
            )
          );
          proxy = loc.proxyPass;
          pinned = lib.all (s: lib.hasInfix s loc.extraConfig) [
            "proxy_ssl_certificate /run/keys/main.crt;"
            "proxy_ssl_certificate_key /run/keys/main.key;"
            "proxy_ssl_trusted_certificate /run/keys/agent.crt;"
            "proxy_ssl_verify on;"
            "proxy_ssl_name agent.test;"
          ];
          # the main host carries no unit of a preview
          mainUnits = lib.filter (lib.hasPrefix "muelle-preview") (lib.attrNames main.systemd.services);
          mainPrograms = main.services.muelle.settings.previews.php;
          data = {
            listen = map (l: { inherit (l) addr port ssl; }) data.listen;
            client = lib.hasInfix "ssl_verify_client on;" data.extraConfig;
            pin = lib.hasInfix "ssl_client_certificate /run/keys/main.crt;" data.extraConfig;
            upstream = data.locations."/".proxyPass;
          };
          agentFailed = lib.filter (m: !(lib.hasInfix "no site has backups" m)) (
            map (a: a.message) (
              lib.filter (a: !a.assertion && lib.hasPrefix "services.muelle" a.message) agent.assertions
            )
          );
        };
        expected = {
          mainFailed = [ ];
          proxy = "https://agent.test:8444";
          pinned = true;
          mainUnits = [ ];
          mainPrograms = "/nonexistent";
          data = {
            listen = [
              {
                addr = "0.0.0.0";
                port = 8444;
                ssl = true;
              }
            ];
            client = true;
            pin = true;
            upstream = "http://unix:/run/muelle/preview/$muelle_label/web.sock:";
          };
          agentFailed = [ ];
        };
      };
  };
in
{
  failures = lib.runTests tests;
  # for checks.config-parity
  settings =
    (pkgs.formats.json { }).generate "muelle-config.json"
      (eval (
        lib.recursiveUpdate wordpress {
          services.muelle.backups.destinations.local.repo = "/var/lib/borg-test";
          services.muelle.agent = {
            enable = true;
            listen = "127.0.0.1:8443";
            certFile = "/run/keys/agent.crt";
            keyFile = "/run/keys/agent.key";
            clientCertFile = "/run/keys/main.crt";
          };
          services.muelle.executors.far = {
            address = "agent.test:8443";
            certFile = "/run/keys/main.crt";
            keyFile = "/run/keys/main.key";
            serverCertFile = "/run/keys/agent.crt";
          };
          services.muelle.agent.previews.enable = true;
          services.muelle.previews.enable = true;
        }
      )).services.muelle.settings;
}
