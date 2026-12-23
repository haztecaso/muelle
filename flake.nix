{
  description = "muelle: pull-based CI/CD for static sites on a NixOS host";

  inputs.nixpkgs.url = "github:nixos/nixpkgs/nixos-unstable";
  inputs.openspec = {
    url = "github:Fission-AI/OpenSpec";
    inputs.nixpkgs.follows = "nixpkgs";
  };
  inputs.git-hooks = {
    url = "github:cachix/git-hooks.nix";
    inputs.nixpkgs.follows = "nixpkgs";
  };

  outputs =
    {
      self,
      nixpkgs,
      openspec,
      git-hooks,
    }:
    let
      systems = [
        "x86_64-linux"
        "aarch64-linux"
      ];
      forAll = f: nixpkgs.lib.genAttrs systems (system: f nixpkgs.legacyPackages.${system});

      # checks.toml is the one list of checks (see scripts/check). The ones with a
      # `hook` become git hooks of their own, and a gate on push runs the rest.
      # These hooks run in the dev shell, with the network and the uv cache, so they
      # are deliberately not a flake check: `nix flake check` has its own checks below.
      manifest = builtins.fromTOML (builtins.readFile ./checks.toml);
      hooksFor =
        pkgs:
        git-hooks.lib.${pkgs.stdenv.hostPlatform.system}.run {
          src = ./.;
          package = pkgs.prek;
          hooks =
            builtins.listToAttrs (
              map (check: {
                # a prefix: names like `nixfmt` or `ruff-format` also name hooks that git-hooks.nix defines
                name = "muelle-${check.name}";
                value = {
                  enable = true;
                  inherit (check) name;
                  entry = "scripts/check exec ${check.name}";
                  files = check.files or "";
                  pass_filenames = check.pass_filenames or false;
                  stages = [ check.hook ];
                };
              }) (builtins.filter (check: check ? hook) manifest.check)
            )
            // {
              muelle-gate = {
                enable = true;
                name = "gate";
                entry = "scripts/check gate";
                stages = [ "pre-push" ];
                always_run = true;
                pass_filenames = false;
                verbose = true;
              };
            };
        };
    in
    {
      nixosModules.default = import ./nix/modules;

      packages = forAll (pkgs: rec {
        muelle = pkgs.callPackage ./package.nix { };
        default = muelle;
        docs = import ./nix/docs.nix {
          inherit (pkgs) lib;
          inherit pkgs;
          inherit (nixpkgs.lib) nixosSystem;
        };
      });

      checks = forAll (
        pkgs:
        let
          inherit (self.packages.${pkgs.stdenv.hostPlatform.system}) muelle docs;
          eval = import ./tests/eval.nix {
            inherit pkgs;
            inherit (nixpkgs.lib) nixosSystem;
            muelleModule = self.nixosModules.default;
          };
        in
        {
          package = muelle;
          inherit docs;
          # internal links and anchors only: the sandbox has no network
          docs-links =
            pkgs.runCommand "muelle-docs-links"
              {
                nativeBuildInputs = [ pkgs.lychee ];
                SSL_CERT_FILE = "${pkgs.cacert}/etc/ssl/certs/ca-bundle.crt";
              }
              ''
                # 404.html resolves links against site-url (/muelle/), as served on Pages
                lychee --offline --include-fragments --no-progress --exclude-path 404.html --root-dir ${docs} ${docs}
                touch $out
              '';
          # fails at evaluation, so `nix flake check --no-build` runs it too
          eval =
            if eval.failures == [ ] then
              pkgs.runCommand "muelle-eval" { } "touch $out"
            else
              throw "module eval tests failed:\n${nixpkgs.lib.generators.toPretty { } eval.failures}";
          config-parity = import ./tests/config-parity.nix {
            inherit pkgs muelle;
            inherit (eval) settings;
          };
          # the logic of the managed must-use plugins, run against a stub of WordPress
          mu-plugins = pkgs.runCommand "muelle-mu-plugins" { nativeBuildInputs = [ pkgs.php ]; } ''
            php ${./tests/php/hardening-test.php} ${./nix/modules/wordpress/mu-plugins/hardening.php}
            touch $out
          '';
          vm = pkgs.testers.runNixOSTest (
            import ./tests/vm.nix { muelleModule = self.nixosModules.default; }
          );
          vm-executor = pkgs.testers.runNixOSTest (
            import ./tests/vm-executor.nix { muelleModule = self.nixosModules.default; }
          );
        }
      );

      devShells = forAll (
        pkgs:
        let
          hooks = hooksFor pkgs;
        in
        {
          default = pkgs.mkShell {
            packages = [
              pkgs.uv
              pkgs.python314
              pkgs.commitizen
              pkgs.nixfmt
              pkgs.actionlint
              openspec.packages.${pkgs.stdenv.hostPlatform.system}.default
            ]
            ++ hooks.enabledPackages;
            env.UV_PYTHON_DOWNLOADS = "never";
            # installs the git hooks (idempotent); .envrc enters this shell on its own
            shellHook = hooks.shellHook;
          };
        }
      );

      formatter = forAll (pkgs: pkgs.nixfmt);
    };
}
