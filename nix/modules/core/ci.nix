# Options of a site deployed from CI: imported into the site submodule of
# every kind whose builds arrive through `/hooks/<site>`. Its values reach
# core through the site's registry entry (`ci`).
#
#   imports = [ (import ../core/ci.nix { inherit lib cfg; }) ];
{
  lib,
  # config.services.muelle, for the global defaults
  cfg,
}:
let
  inherit (lib) mkOption types;
in
{
  options = {
    repo = mkOption {
      type = types.strMatching "[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+";
      example = "octocat/example.com";
      description = "GitHub repository (owner/name) allowed to deploy this site. Artifacts are only fetched from its API.";
    };
    secretFile = mkOption {
      type = types.path;
      description = ''
        File holding the HMAC secret for this site (e.g. an agenix secret path).
        Read by systemd through LoadCredential, so it can stay root-only.
        Use a hex string (`openssl rand -hex 32`).
      '';
    };
    envs = mkOption {
      type = types.listOf (
        types.enum [
          "prod"
          "next"
          "preview"
        ]
      );
      default = [
        "prod"
        "next"
        "preview"
      ];
      description = "Environments this site may deploy to. `[ \"prod\" ]` disables next and previews.";
    };
    prodBranches = mkOption {
      type = types.nullOr (types.listOf types.str);
      default = [ "main" ];
      example = [
        "main"
        "release"
      ];
      description = ''
        Branches allowed to deploy to prod; requests for prod from any other
        branch are rejected. Null allows every branch. The branch comes from
        the signed payload, so this guards against mistakes (a feature branch
        deploying to prod), not against a leaked secret.
      '';
    };
    prodUrl = mkOption {
      type = types.str;
      example = "https://example.com";
      defaultText = lib.literalExpression ''"https://''${domain}" if domain is set'';
      description = "Public URL of the prod environment, reported back to CI.";
    };
    publicApex = mkOption {
      type = types.nullOr types.str;
      default = null;
      internal = true;
      description = "Apex of the next/preview URLs reported back to CI (`<slot>.<apex>`). Null: `<slot>-<site>.<domain>`. Set by `publicPreviews`.";
    };
    previewTtlDays = mkOption {
      type = types.nullOr types.ints.positive;
      default = cfg.previewTtlDays;
      defaultText = lib.literalExpression "config.services.muelle.previewTtlDays";
      description = "Days after its last deploy a preview of this site is removed. Null keeps previews until pruned by count.";
    };
  };
}
