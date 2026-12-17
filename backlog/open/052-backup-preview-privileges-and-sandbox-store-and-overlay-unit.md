+++
title = "Backup preview privileges and sandbox: store and overlay units, writable site files, plain transport and the data plane"
type = "bug"
origin = "explore"
created = 2026-12-17
labels = []
prs = []
+++

Found while checking the specs against the code. Capability: `previews/backup-previews`. The spec states only what is true (the four services that run site code are confined; mounts are read-only); the following is left out until fixed.

- **The store and overlay services are not confined** (`nix/modules/core/previews.nix:501-541`). `muelle-preview-store@` runs as `muelle-backup` with `CAP_SYS_ADMIN`, with network and without `MemoryMax`; `muelle-preview-overlay@` runs as **root** with `CAP_SYS_ADMIN` and `CAP_DAC_OVERRIDE`, also without a memory limit. Only the db, import, php and web services use the sandbox at `previews.nix:177-201`. Add `MemoryMax`, and `PrivateNetwork` where the repository is local; at least document it.
- **Writes into the site files probably fail**: the sandbox has `ProtectSystem=strict` and `ReadWritePaths` of only `${run}/%i` and `${scratch}/%i/db` (`previews.nix:177-201`); the overlay's upper layer `${scratch}/%i/upper` is not listed, so uploads and any other file write under the site root likely fail with `EROFS` (systemd remounts submounts read-only in the unit's namespace). `preview.py:11` and [[023]] promise a writable overlay; the specs therefore keeps only settings (the database) and sessions. Add a VM subtest where PHP writes `wp-content/uploads/x`, then fix `ReadWritePaths` or drop the promise.
- **`insecureTransport` covers only the job API** (`nix/modules/core/executors.nix:57-65`, `109-113`): the previews' data plane always requires mutual TLS (`previews.nix:447-456`, `476-484`, `681-686`), and with `insecureTransport` and no certificates `${executor.certFile}` interpolates null (`previews.nix:450`). Either add an insecure data plane or assert "dataAddress needs certFile, keyFile and serverCertFile" and fix the option descriptions. The specs only that the job API is plain when asked.
- **Backup previews of one executor are not isolated from each other** (one user `muelle-preview`, `previews.nix:344-348`) and the store unit holds the destination credentials (`previews.nix:515`): documented as a limitation in the spec; consider a user per preview.
- **No security headers on the backup preview vhosts** (`previews.nix:325-359`, `567`), which also strip the upstream CSP (`previews.nix:161`): consider HSTS and nosniff, see [[033]].
- **`X-Muelle-Origin`** (`preview.py:343`) reaches the visitor; harmless, hide it.
- **Group `muelle`** gives anything in it access to the root preview helper (`previews.nix:511`) and, via `muelle-backup`, to the helper sockets: see [[053]].

Related: [[051]], [[053]].
