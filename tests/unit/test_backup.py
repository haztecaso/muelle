import fcntl
import json
from datetime import UTC, datetime
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

import pytest

from muelle import backup
from muelle.config import Config
from muelle.helper import HelperError
from muelle.store import BorgError
from muelle.wordpress import WordPressSite


def wp_site(name: str) -> WordPressSite:
    return WordPressSite.from_json(name, {"kind": "wordpress", "root": f"/srv/w/{name}", "app_name": name})


def test_archive_name_and_glob():
    site = wp_site("foo")
    now = datetime(2026, 12, 10, 3, 30, 5, tzinfo=UTC)
    name = backup.archive_name(site, now)
    assert name == "wordpress_foo_20261210T033005Z"
    assert fnmatchcase(name, backup.archive_glob(site))


def test_glob_does_not_match_a_site_that_extends_the_name():  # foo vs foo-1
    foo, foo1 = wp_site("foo"), wp_site("foo-1")
    other = backup.archive_name(foo1, datetime(2026, 12, 10, tzinfo=UTC))
    assert not fnmatchcase(other, backup.archive_glob(foo))


def test_exclude_patterns_exclude_contents_not_the_directory():
    assert backup.exclude_patterns(Path("/srv/w/a.test"), ["wp-content/cache", "wp-content/upgrade/"]) == [
        "srv/w/a.test/wp-content/cache/**",
        "srv/w/a.test/wp-content/upgrade/**",
    ]


def test_locks_are_exclusive_and_released(tmp_path):
    lock = tmp_path / "backups" / "locks" / "a.lock"
    with backup.locked(tmp_path, ["b", "a"]), lock.open("a") as other, pytest.raises(BlockingIOError):
        fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
    with lock.open("a") as other:
        fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)


def make_config(tmp_path, mode="dump", prune="host", dests=("nas", "cloud")):
    return Config.from_json(
        {
            "domain": "m.test",
            "base_dir": str(tmp_path / "www"),
            "state_dir": str(tmp_path / "state"),
            "max_skew": 300,
            "keep_releases": 3,
            "keep_previews": 3,
            "max_artifact_bytes": 1,
            "max_extracted_bytes": 1,
            "max_artifact_files": 1,
            "sites": {
                "shop": {
                    "kind": "wordpress",
                    "root": "/srv/w/shop.test",
                    "app_name": "wpshop",
                    "capabilities": ["backup"],
                    "helper": {"user": "wpshop", "socket": str(tmp_path / "shop.sock")},
                    "backup": {
                        "maintenance_mode": mode,
                        "excludes": ["wp-content/cache"],
                        "spool": str(tmp_path / "spool"),
                    },
                }
            },
            "backups": {
                "destinations": {
                    d: {"repo": f"r-{d}", "prune": prune, "passphrase": False, "ssh_key": False} for d in dests
                },
                "retention": {"within": None, "daily": 7, "weekly": 0, "monthly": 0, "yearly": 0},
                "stale_after_hours": 36,
            },
        }
    )


class FakeStore:
    def __init__(self, events, name, fail=False):
        self.events, self.name, self.fail = events, name, fail

    def create(self, name, paths, excludes):
        self.events.append(f"create:{self.name}")
        if self.fail:
            raise BorgError("boom")
        return {"archive": {"name": name}}

    def prune(self, glob, retention):
        self.events.append(f"prune:{self.name}")


def run_with(config, events, active=False, fail_dump=False, fail_dest=()):
    def request(site, action, params=None):
        events.append(f"{action}:{(params or {}).get('state', '')}")
        if action == "maintenance" and (params or {})["state"] == "status":
            return {"active": active}
        if action == "dump" and fail_dump:
            raise HelperError("dump failed")
        return {}

    stores: dict[str, Any] = {d: FakeStore(events, d, fail=d in fail_dest) for d in config.backups.destinations}
    return backup.run_site(config, "shop", stores, request=request, now=lambda: datetime(2026, 12, 10, tzinfo=UTC))


def test_dump_mode_releases_the_site_before_archiving(tmp_path):
    ev = []
    result = run_with(make_config(tmp_path), ev)
    assert ev == [
        "maintenance:status",
        "maintenance:on",
        "dump:",
        "maintenance:off",
        "create:nas",
        "prune:nas",
        "create:cloud",
        "prune:cloud",
        "cleanup:",
    ]
    assert result["ok"] and result["destinations"]["nas"]["archive"] == "wordpress_shop_20261210T000000Z"


def test_full_mode_releases_the_site_after_archiving(tmp_path):
    ev = []
    run_with(make_config(tmp_path, mode="full"), ev)
    assert ev.index("create:cloud") < ev.index("maintenance:off")


def test_off_mode_never_touches_maintenance(tmp_path):
    ev = []
    run_with(make_config(tmp_path, mode="off"), ev)
    assert not [e for e in ev if e.startswith("maintenance")]


def test_a_site_already_in_maintenance_is_left_alone_but_backed_up(tmp_path):
    ev = []
    result = run_with(make_config(tmp_path), ev, active=True)
    assert "maintenance:on" not in ev and "maintenance:off" not in ev
    assert "create:nas" in ev and result["ok"] and result["maintenance_was_active"] is True


def test_maintenance_is_switched_off_when_the_dump_fails(tmp_path):
    ev = []
    result = run_with(make_config(tmp_path), ev, fail_dump=True)
    assert "maintenance:off" in ev and not any(e.startswith("create") for e in ev)
    assert not result["ok"] and "dump failed" in result["error"]


def test_one_failing_destination_does_not_stop_the_other(tmp_path):
    ev = []
    result = run_with(make_config(tmp_path), ev, fail_dest=("nas",))
    assert "create:cloud" in ev and "prune:nas" not in ev
    assert not result["ok"]
    assert result["destinations"]["nas"]["ok"] is False and result["destinations"]["cloud"]["ok"] is True


def test_external_prune_destinations_are_not_pruned(tmp_path):
    ev = []
    run_with(make_config(tmp_path, prune="external"), ev)
    assert not any(e.startswith("prune") for e in ev)


def test_the_run_is_recorded(tmp_path):
    cfg = make_config(tmp_path)
    run_with(cfg, [])
    saved = json.loads((tmp_path / "state" / "backups" / "shop.run.json").read_text())
    assert saved["ok"] is True and saved["site"] == "shop" and "started" in saved and "finished" in saved
