"""The `previews` part of the config JSON: backup previews (ADR 0003)."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Self

from .sites import build


@dataclass(frozen=True, kw_only=True)
class PreviewConfig:
    """Previews of this host. `executor` is the one that runs them (main host side); the rest is
    what the agent's host needs: where scratch data, runtime files and the privileged helper's
    socket are, the identity previews run as, and the programs they run (store paths)."""

    executor: str
    scratch_dir: Path
    run_dir: Path
    socket: Path
    user: str
    web_group: str
    default_ttl: int
    max_ttl: int
    max_previews: int
    mariadb: Path
    php: Path
    php_ini: Path
    nginx: Path

    @classmethod
    def from_json(cls, data: dict[str, Any], what: str) -> Self:
        paths = {
            k: Path(data[k])
            for k in ("scratch_dir", "run_dir", "socket", "mariadb", "php", "php_ini", "nginx")
            if k in data
        }
        return build(cls, data, what, **paths)
