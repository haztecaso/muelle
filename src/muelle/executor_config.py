"""The `executors` and `agent` parts of the config JSON.

Certificates and keys are paths on the host that uses them, not in the Nix
store: the muelle user reads the client side, the agent unit receives the
server side as systemd credentials.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Self

from .sites import ConfigError, build


def _paths(data: dict[str, Any], *keys: str) -> dict[str, Any]:
    return {k: Path(data[k]) for k in keys if data.get(k) is not None}


@dataclass(frozen=True, kw_only=True)
class ExecutorConfig:
    """Where to reach an agent: its unix `socket` (same host) or its `address` (`host:port`).

    With an address, `cert` and `key` are our client certificate and `server_cert` the
    agent's, pinned; `insecure` talks plain HTTP instead (only on a network that
    already authenticates and encrypts)."""

    socket: Path | None = None
    address: str | None = None
    cert: Path | None = None
    key: Path | None = None
    server_cert: Path | None = None
    insecure: bool = False

    @classmethod
    def from_json(cls, data: dict[str, Any], what: str) -> Self:
        ex = build(cls, data, what, **_paths(data, "socket", "cert", "key", "server_cert"))
        if (ex.socket is None) == (ex.address is None):
            raise ConfigError(f"{what}: exactly one of socket and address")
        if ex.address and not ex.insecure and not (ex.cert and ex.key and ex.server_cert):
            raise ConfigError(f"{what}: cert, key and server_cert are required unless insecure")
        return ex


@dataclass(frozen=True, kw_only=True)
class AgentConfig:
    """The agent of this host: records in `jobs_dir`, a unix `socket`, and with `listen`
    (`host:port`) also TCP, TLS unless `insecure`, from `cert`/`key`, trusting only `client_cert`."""

    jobs_dir: Path
    socket: Path
    listen: str | None = None
    cert: Path | None = None
    key: Path | None = None
    client_cert: Path | None = None
    insecure: bool = False
    max_skew: int = 300
    workers: int = 4

    @classmethod
    def from_json(cls, data: dict[str, Any], what: str) -> Self:
        agent = build(cls, data, what, **_paths(data, "jobs_dir", "socket", "cert", "key", "client_cert"))
        if agent.listen and not agent.insecure and not (agent.cert and agent.key and agent.client_cert):
            raise ConfigError(f"{what}: cert, key and client_cert are required to listen with TLS")
        return agent
