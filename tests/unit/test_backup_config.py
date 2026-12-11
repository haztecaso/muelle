import pytest

from muelle.backup_config import Backups, Retention
from muelle.sites import ConfigError

DATA = {
    "destinations": {"nas": {"repo": "ssh://u@nas.test/./r", "prune": "host", "passphrase": False, "ssh_key": True}},
    "retention": {"within": "1d", "daily": 7, "weekly": 4, "monthly": 12, "yearly": 0},
    "stale_after_hours": 36,
    "compact_every_days": 7,
}


def test_from_json():
    b = Backups.from_json(DATA, "backups")
    assert b.destinations["nas"].repo == "ssh://u@nas.test/./r"
    assert b.destinations["nas"].ssh_key and not b.destinations["nas"].passphrase
    assert b.stale_after_hours == 36
    assert b.compact_every_days == 7


def test_unknown_prune_mode_is_refused():
    bad = {**DATA, "destinations": {"x": {"repo": "r", "prune": "never", "passphrase": False, "ssh_key": False}}}
    with pytest.raises(ConfigError, match="prune"):
        Backups.from_json(bad, "backups")


def test_unknown_key_is_refused():
    with pytest.raises(ConfigError, match="unknown keys"):
        Backups.from_json({**DATA, "extra": 1}, "backups")


def test_retention_borg_args_skips_zero_and_none():
    r = Retention(within="1d", daily=7, weekly=0, monthly=12, yearly=0)
    assert r.borg_args() == ["--keep-within", "1d", "--keep-daily", "7", "--keep-monthly", "12"]
    assert Retention(within=None, daily=0, weekly=0, monthly=0, yearly=0).borg_args() == []
