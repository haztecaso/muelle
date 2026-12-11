import fcntl
import json
from datetime import UTC, datetime
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any, cast

import pytest
from helpers import make_config

from muelle import backup
from muelle.helper import HelperError
from muelle.store import BorgError, BorgStore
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
        "fm:srv/w/a.test/wp-content/cache/*",
        "fm:srv/w/a.test/wp-content/upgrade/*",
    ]


def test_locks_are_exclusive_and_released(tmp_path):
    lock = tmp_path / "backups" / "locks" / "a.lock"
    with backup.locked(tmp_path, ["b", "a"]), lock.open("a") as other, pytest.raises(BlockingIOError):
        fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
    with lock.open("a") as other:
        fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)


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


def test_make_stores_environment(tmp_path):
    cfg = make_config(tmp_path, dests=("nas",))
    (store,) = backup.make_stores(cfg, tmp_path / "cred").values()
    assert isinstance(store, BorgStore)
    assert store.env == {"BORG_UNKNOWN_UNENCRYPTED_REPO_ACCESS_IS_OK": "yes"}


class CompactStore:
    def __init__(self, events, name, fail=False):
        self.events, self.name, self.fail = events, name, fail

    def compact(self):
        self.events.append(f"compact:{self.name}")
        if self.fail:
            raise BorgError("boom")


def test_compact_runs_once_and_waits_for_the_period(tmp_path):
    cfg = make_config(tmp_path)  # compact_every_days: 7
    ev: list[str] = []
    stores: dict[str, Any] = {"nas": CompactStore(ev, "nas")}
    day = datetime(2026, 12, 10, tzinfo=UTC)
    assert backup._compact(cfg, stores, now=lambda: day) == 0
    assert backup._compact(cfg, stores, now=lambda: day.replace(day=15)) == 0  # 5 days later
    assert ev == ["compact:nas"]
    assert backup._compact(cfg, stores, now=lambda: day.replace(day=17)) == 0  # 7 days later
    assert ev == ["compact:nas", "compact:nas"]


def test_a_failed_compact_counts_and_is_retried(tmp_path):
    cfg = make_config(tmp_path)
    ev: list[str] = []
    day = datetime(2026, 12, 10, tzinfo=UTC)
    assert backup._compact(cfg, cast("Any", {"nas": CompactStore(ev, "nas", fail=True)}), now=lambda: day) == 1
    assert backup._compact(cfg, cast("Any", {"nas": CompactStore(ev, "nas")}), now=lambda: day) == 0
    assert ev == ["compact:nas", "compact:nas"]


def test_run_compacts_only_the_destinations_it_pruned(tmp_path, monkeypatch):
    cfg = make_config(tmp_path, dests=("nas", "cloud"))
    seen: list[list[str]] = []
    monkeypatch.setattr(
        backup,
        "run_site",
        lambda c, n, s: {"ok": True, "destinations": {"nas": {"ok": True, "pruned": True}, "cloud": {"ok": True}}},
    )
    monkeypatch.setattr(backup, "_compact", lambda c, s: seen.append(sorted(s)) or 0)
    monkeypatch.setattr("muelle.backup_inventory.refresh", lambda *a, **k: {})
    monkeypatch.setattr("muelle.backup_inventory.refresh_repositories", lambda *a, **k: False)
    stores: dict[str, Any] = {"nas": object(), "cloud": object()}
    assert backup.run(cfg, stores) == 0
    assert seen == [["nas"]]


def test_a_pruned_destination_is_marked(tmp_path):
    result = run_with(make_config(tmp_path), [])
    assert result["destinations"]["nas"]["pruned"] is True
    ext = run_with(make_config(tmp_path, prune="external"), [])
    assert "pruned" not in ext["destinations"]["nas"]


class OrphanStore:
    def __init__(self, names):
        self.names, self.events = names, []

    def list(self, glob):
        return [{"name": n} for n in self.names]

    def delete(self, glob):
        self.events.append(f"delete:{glob[:20]}")

    def compact(self):
        self.events.append("compact")

    def repo_info(self):
        raise BorgError("skip")


def test_delete_orphan_only_deletes_reported_orphans(tmp_path):
    cfg = make_config(tmp_path, dests=("nas",))
    nas = OrphanStore(["wordpress_old_20261201T000000Z", "wordpress_shop_20261201T000000Z"])
    stores: dict[str, Any] = {"nas": nas}
    assert backup.delete_orphan(cfg, stores, "wordpress_shop") == 0  # configured site: refused
    assert nas.events == []
    assert backup.delete_orphan(cfg, stores, "wordpress_old") == 0
    assert nas.events == ["delete:wordpress_old_[0-9][", "compact"]


def test_delete_orphan_leaves_external_destinations(tmp_path):
    cfg = make_config(tmp_path, dests=("nas",), prune="external")
    nas = OrphanStore(["wordpress_old_20261201T000000Z"])
    assert backup.delete_orphan(cfg, cast("Any", {"nas": nas}), "wordpress_old") == 0
    assert nas.events == []


def test_a_run_of_one_site_refreshes_the_repository_sizes(tmp_path, monkeypatch):
    from muelle import backup_inventory

    class Repo:
        def list(self, glob):
            return []

        def repo_info(self):
            return {"cache": {"stats": {"total_size": 30, "unique_csize": 20}}}

    cfg = make_config(tmp_path, dests=("nas",))
    monkeypatch.setattr(backup, "run_site", lambda c, n, s: {"ok": True, "destinations": {"nas": {"ok": True}}})
    monkeypatch.setattr("muelle.backup_inventory.refresh", lambda *a, **k: {})
    monkeypatch.setattr(backup, "_compact", lambda c, s: 0)
    assert backup.run(cfg, cast("Any", {"nas": Repo()}), only="shop") == 0
    assert backup_inventory.read_repositories(cfg)["nas"]["total_size"] == 30
