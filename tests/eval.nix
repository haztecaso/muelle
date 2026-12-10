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
          capabilities = [ "deploy" ];
          repo = "owner/demo";
        };
        prodonly = {
          kind = "static";
          domain = null;
          prodUrl = "https://prodonly.test";
          capabilities = [ "deploy" ];
          repo = "owner/prodonly";
        };
        pub = {
          kind = "static";
          domain = "pub.test";
          prodUrl = "https://pub.test";
          capabilities = [ "deploy" ];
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

    testSettings = {
      expr = default.services.muelle.settings.sites;
      expected = {
        demo = {
          kind = "static";
          repo = "owner/demo";
          envs = [
            "prod"
            "next"
            "preview"
          ];
          prod_url = "https://demo.test";
          public_apex = null;
          preview_ttl_days = 30;
          prod_branches = [ "main" ];
          artifact_url_prefix = "https://api.github.com/repos/owner/demo/";
        };
        prodonly = {
          kind = "static";
          repo = "owner/prodonly";
          envs = [ "prod" ];
          prod_url = "https://prodonly.test";
          public_apex = null;
          preview_ttl_days = 30;
          prod_branches = null;
          artifact_url_prefix = "https://api.github.com/repos/owner/prodonly/";
        };
        pub = {
          kind = "static";
          repo = "owner/pub";
          envs = [
            "prod"
            "next"
            "preview"
          ];
          prod_url = "https://pub.test";
          public_apex = "pub.test";
          preview_ttl_days = 30;
          prod_branches = [ "main" ];
          artifact_url_prefix = "https://api.github.com/repos/owner/pub/";
        };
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
  };
in
{
  failures = lib.runTests tests;
  # for checks.config-parity
  settings = (pkgs.formats.json { }).generate "muelle-config.json" default.services.muelle.settings;
}
