+++
title = "Executor assertions only fire when the agent is enabled"
type = "bug"
origin = "explore"
created = 2026-12-17
labels = []
prs = []
closed = "implemented"
closed_at = 2026-12-23
+++

Split from [[053]] so that it can be fixed on its own. Capability: `previews/backup-previews` (also `operations/host-contract`).

The spec says "on a host that runs an agent" until this is fixed.

The per-executor assertions in `nix/modules/core/executors.nix:141-163` ("set exactly one of socket and address", "address needs certFile, keyFile and serverCertFile or insecureTransport") sit inside `mkIf acfg.enable`. A main host without a local agent (the usual remote case) never evaluates them: with `previews.enable` and an executor that has both a socket and an address, or an address without certificates, evaluation succeeds. The Python `Config.load()` then raises `ConfigError` (`src/muelle/executor_config.py:38-41`, `205-208`) in every command, including the receiver and every unit, after a successful `nixos-rebuild`. Verified with `nix eval` probes (both cases evaluate fine without `agent.enable`). `tests/eval.nix:1563-1588` always sets `agent.enable`.

Fix: move the two `mapAttrsToList` assertions out of the `mkIf` (to `cfg.enable || acfg.enable`) and add an eval test for an `address` executor without certificates and no agent. Same for "unknown executor", which is asserted (`previews.nix:413-416`) but has no eval test.

Done when: the assertions are evaluated on a host without a local agent, an eval test covers an executor with both a socket and an address and one with an address and no certificates, and the spec drops the qualification.
