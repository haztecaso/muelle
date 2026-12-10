# The site helper: per registry entry with a `helper`, a socket that only the
# muelle group can connect to and a service that runs one request per
# connection as the site's user, sandboxed (`muelle-site-helper`).
{
  config,
  lib,
  ...
}:
let
  inherit (lib) mkOption types;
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
      description = "Seconds a helper request may run before systemd stops it (`RuntimeMaxSec`).";
    };
    maxConnections = mkOption {
      type = types.ints.positive;
      default = 4;
      description = "Requests served at once per site (`MaxConnections`); further connections are refused until one ends.";
    };
  };
}
