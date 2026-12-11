"""The `backups` part of the config JSON: where site backups go and how long they are kept.

Secrets (repository passphrase, SSH key) are not in the JSON: the backup unit
receives them as systemd credentials named `pass-<destination>` and
`key-<destination>`; `passphrase` and `ssh_key` say which exist.
"""

from dataclasses import dataclass
from typing import Any, Self

from .sites import ConfigError, build

PRUNE_MODES = ("host", "external")


@dataclass(frozen=True, kw_only=True)
class Destination:
    """A borg repository shared by every site. `prune`: "host" prunes it after each backup, "external" never does."""

    repo: str
    prune: str
    passphrase: bool
    ssh_key: bool

    @classmethod
    def from_json(cls, data: dict[str, Any], what: str) -> Self:
        dest = build(cls, data, what)
        if dest.prune not in PRUNE_MODES:
            raise ConfigError(f"{what}: prune must be one of {PRUNE_MODES}, not {dest.prune!r}")
        return dest


@dataclass(frozen=True, kw_only=True)
class Retention:
    within: str | None
    daily: int
    weekly: int
    monthly: int
    yearly: int

    @classmethod
    def from_json(cls, data: dict[str, Any], what: str) -> Self:
        return build(cls, data, what)

    def borg_args(self) -> list[str]:
        """The `borg prune --keep-*` arguments; zero or unset rules are left out."""
        rules = [
            ("--keep-within", self.within),
            ("--keep-daily", self.daily),
            ("--keep-weekly", self.weekly),
            ("--keep-monthly", self.monthly),
            ("--keep-yearly", self.yearly),
        ]
        return [part for flag, value in rules if value for part in (flag, str(value))]


@dataclass(frozen=True, kw_only=True)
class Backups:
    destinations: dict[str, Destination]
    retention: Retention
    stale_after_hours: int
    compact_every_days: int

    @classmethod
    def from_json(cls, data: dict[str, Any], what: str) -> Self:
        dests = {
            n: Destination.from_json(d, f"{what}.destinations.{n}") for n, d in data.get("destinations", {}).items()
        }
        retention = Retention.from_json(data.get("retention", {}), f"{what}.retention")
        return build(cls, data, what, destinations=dests, retention=retention)
