+++
title = "Remote executors (agent on a secondary host)"
type = "idea"
origin = "manual"
created = 2026-12-10
labels = [
    "roadmap",
]
github = 58
prs = [
    91,
]
closed = "implemented"
closed_at = 2026-12-11
+++

## Context and goal

Heavy work (backup previews, staging updates, e2e and quality checks) should be able to run on a **secondary executor host**, proxied through the main host. muelle must stay agnostic of the operator's topology: no host names, no assumptions about VPNs or private networks.

Blocked by [[015]].

## Initial proposal (to review)

- Main host: `services.muelle.executors.<name> = { address, transport options }`. Executor host: `services.muelle.agent.enable` (same package, agent role).
- Two planes: **control** (signed/authenticated jobs main → agent, status back) and **data** (HTTP of previews, proxied by the main host's nginx to the agent).
- Transport options analysed:
  - **SSH with a forced command** (`restrict,command="muelle-agent serve"`): authentication and encryption from SSH, no new port, asymmetric (a compromised agent cannot command the main host). Key deployment: one key pair, the private key as a secret on the main host, the public key in the agent's options. Does not cover the data plane.
  - **mTLS over HTTPS** for both planes: server cert on the agent, self-signed client cert of the main host pinned on the agent (`ssl_verify_client`). Two secrets, but it also encrypts the data plane.
  - Rejected: HMAC over HTTP (symmetric secret), ed25519 in Python (runtime dependency).
- Plain HTTP is acceptable only when the operator's network already encrypts and authenticates; muelle cannot assume it. Preview traffic carries admin session cookies. Proposal: TLS by default, explicit `insecureTransport = true` opt-out.
- Internal certificates: (1) ACME DNS-01 with a real name resolving to a private address (no private CA); (2) self-signed + pinning (`proxy_ssl_trusted_certificate`, `proxy_ssl_verify on`); (3) private CA, only worth it with many agents.
- Current leaning: **mTLS**, since SSH does not remove the need for TLS on the data plane.
- Replay protection: id + timestamp, `O_EXCL` spool files as today.
- A local executor (same host) for tests and single-host setups.

## Open decisions

- Transport: mTLS vs SSH (+ TLS for data).
- Certificate strategy (1, 2 or 3).
- Job protocol: synchronous calls vs queued jobs with status polling; log streaming.

## When starting this issue

- [ ] Refresh this issue's context with what the blocking issues actually resolved and implemented.
- [ ] Review ADR 0001 (decoupling): does this phase couple something new, or is it time to decouple something?
- [ ] Review `docs/src/explanation/host-contract.md` and update it with any new host assumption.
- [ ] Resolve the open decisions above (or record why they are deferred) before implementing.

## Comments

### 2026-12-11T12:15:30Z

**Requirements from the [[023]] spike** (full report: [[023]] (comment of 2026-12-11T12:15:23Z)).

- An executor that runs backup previews needs the borg repository secrets of the destination, a `borg mount` unit with `CAP_SYS_ADMIN` + `CAP_DAC_READ_SEARCH` (no setuid `fusermount` needed), `/dev/fuse`, overlayfs, cgroup v2 and systemd transient units (`DynamicUser`, `PrivateNetwork`, `RuntimeMaxSec`). So **the agent holds backup secrets**: a job must name an archive and an action from a fixed list, never a command, and the main host must not be able to widen what the agent does.
- Previews are long-running with several phases (mount, database import, serve, expire) and must clean up idempotently, so **jobs need a state record** (queued/running/ready/failed/expired) readable by the main host, not a synchronous call.
- Scratch space cannot be under `/tmp` or `/var/tmp` when units use `DynamicUser` (private tmp); the agent's state directory is bound into those units.
- Data plane: php-fpm and MariaDB of a preview only listen on unix sockets (`PrivateNetwork=yes`), so only nginx on the executor needs to be reachable from the main host.

Still open here, and to be compared with a prototype before deciding: transport (mTLS vs SSH forced command), certificate strategy and job protocol.

### 2026-12-11T12:26:02Z

**Spike result ([[022]], transport).** Two throwaway prototypes on one machine, stdlib Python only on the agent side; nothing of them is merged.

#### mTLS, self-signed, pinned both ways

`ssl.SSLContext(PROTOCOL_TLS_SERVER)` with `verify_mode=CERT_REQUIRED` and `load_verify_locations(<main cert>)`; the client pins the agent's certificate with `ssl.create_default_context(cafile=<agent cert>)` and connects by IP or name listed in the SAN.

| Case | Result |
|---|---|
| valid main host | 200, 5.7 ms on a fresh connection |
| no client certificate | rejected (`certificate required`) |
| other self-signed client certificate | rejected (`unknown ca`) |
| client pinning another server certificate (MITM) | rejected (`certificate verify failed`) |

- Works with no CA and no runtime dependency (Python 3.14 trusts a pinned self-signed leaf).
- The same pinned pair covers the **data plane**: `proxy_ssl_certificate`/`proxy_ssl_certificate_key` on the main nginx and `proxy_ssl_trusted_certificate` + `proxy_ssl_verify on` to reach the agent's nginx; one mechanism for both planes.
- Cost: the agent listens on a port; two key pairs; **pinned certificates expire**, so the generator should issue long validity and the docs must say how to rotate (new cert on both sides, overlap while both are trusted).

#### SSH with forced command (`restrict,command="…"`)

Unprivileged `sshd`, ed25519 keys, host key pinned in `known_hosts`.

- A job sent on stdin runs the forced command; **an arbitrary command in the ssh invocation is ignored** (it only shows up in `SSH_ORIGINAL_COMMAND`, which the agent does not execute). `restrict` also disables forwarding, pty and agent forwarding.
- 168 ms per job on a fresh connection (key exchange each time); `ControlMaster` would amortize it, at the price of a persistent socket to manage.
- Needs a system account on the agent, an `authorized_keys` entry and an `sshd` (already there on most NixOS hosts) but **no new listening port**.
- Not a data plane: preview HTTP still needs TLS, or an ssh tunnel (`permitopen`, untested). So SSH means two mechanisms for two planes, or one more moving part (tunnels).

#### The "asymmetry" argument does not separate them

With mTLS the agent holds only the main host's *public* certificate; with SSH only the main host's *public* key. In both cases a compromised agent cannot authenticate to the main host, and neither protocol has the agent initiate anything. What a compromised **main** host can ask is limited by the agent's job schema in both cases, not by the transport.

#### Job protocol

Prototype semantics to adopt either way: `POST /jobs` with `{id, ts, action, args}` (id + timestamp, spool file created with `O_EXCL`, as the webhook receiver does today), the agent answers `202` and keeps a per-job **record** (queued → running → ready/failed/expired, with timestamps, per ADR 0002 a record, not a cache); main polls `GET /jobs/<id>` and may fetch the log. Actions come from a fixed list, arguments are validated, and nothing is ever a command line.

#### Certificate strategy

1. ACME DNS-01 with a real name: no pinning, but forces the operator to own a public name that resolves privately: a network assumption muelle must not make.
2. **Self-signed + pinning**: no DNS, no CA; the operator supplies certificate and key paths by option (secrets stay out of the nix store, loaded with `LoadCredential`), and muelle can ship a command that generates the pair.
3. Private CA: worth it only with many agents; can be added later because options take paths.

#### Recommendation (for the maintainer to confirm)

mTLS with self-signed pinned certificates (option 2); jobs asynchronous with a record per job; `insecureTransport = true` opt-out for operators whose network already authenticates and encrypts. A local executor (same host, no transport) is the first implementation and what tests use.

### 2026-12-11T13:51:07Z

Implemented in PR #91. Departures from this issue's proposal:

- Jobs are asynchronous with a per-job record (`queued/running/succeeded/failed` + log), polled by the submitter, as decided with the maintainer.
- Transport: in-process, unix socket, or mutual TLS with self-signed certificates pinned on both sides. `muelle certs` generates them; paths come from options. `insecureTransport` is an opt-out. SSH with a forced command was prototyped and not chosen (see ADR 0003).
- The agent is unprivileged; what needs root goes through a helper socket reachable only by the `muelle` group.
- A job id is created with `O_EXCL` (replay gives 409) and its timestamp must be within `maxSkew` of the agent's clock.
- Experimental: may change in minor releases.

Details: `docs/src/explanation/decisions/0003-executors-and-previews.md`.
