import fcntl
import json
import threading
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
    def __init__(self, events, name, fail=False, fail_prune=False, create_error=None):
        self.events, self.name, self.fail = events, name, fail
        self.fail_prune, self.create_error = fail_prune, create_error

    def create(self, name, paths, excludes):
        self.events.append(f"create:{self.name}")
        if self.create_error:
            raise self.create_error
        if self.fail:
            raise BorgError("boom")
        return {"archive": {"name": name}}

    def prune(self, glob, retention):
        self.events.append(f"prune:{self.name}")
        if self.fail_prune:
            raise BorgError("prune boom")


def run_with(
    config,
    events,
    active=False,
    fail_dump=False,
    fail_dest=(),
    fail_prune=(),
    create_error=None,
    fail_off=False,
    fail_cleanup=False,
    now=None,
):
    def request(site, action, params=None, timeout=None):
        events.append(f"{action}:{(params or {}).get('state', '')}")
        if action == "maintenance" and (params or {})["state"] == "status":
            return {"active": active}
        if action == "dump" and fail_dump:
            raise HelperError("dump failed")
        if action == "maintenance" and fail_off and (params or {})["state"] == "off":
            raise HelperError("off failed")
        if action == "cleanup" and fail_cleanup:
            raise HelperError("cleanup failed")
        return {}

    stores: dict[str, Any] = {
        d: FakeStore(events, d, fail=d in fail_dest, fail_prune=d in fail_prune, create_error=create_error)
        for d in config.backups.destinations
    }
    return backup.run_site(
        config, "shop", stores, request=request, now=now or (lambda: datetime(2026, 12, 10, tzinfo=UTC))
    )


def test_dump_mode_releases_the_site_before_archiving(tmp_path):
    ev = []
    result = run_with(make_config(tmp_path), ev)
    assert ev == [
        "maintenance:status",
        "maintenance:on",
        "dump:",
        "maintenance:off",
        "create:nas",
        "create:cloud",
        "prune:nas",
        "prune:cloud",
        "cleanup:",
    ]
    assert result["ok"] and result["destinations"]["nas"]["archive"] == "wordpress_shop_20261210T000000Z"


def test_full_mode_releases_the_site_after_archiving_and_prunes_after_that(tmp_path):
    ev = []
    run_with(make_config(tmp_path, mode="full"), ev)
    assert ev == [
        "maintenance:status",
        "maintenance:on",
        "dump:",
        "create:nas",
        "create:cloud",
        "maintenance:off",
        "prune:nas",
        "prune:cloud",
        "cleanup:",
    ]


def test_off_mode_prunes_after_every_archive(tmp_path):
    ev = []
    run_with(make_config(tmp_path, mode="off"), ev)
    assert ev == ["dump:", "create:nas", "create:cloud", "prune:nas", "prune:cloud", "cleanup:"]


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


def test_a_failed_switch_off_after_the_dump_still_archives_and_fails_the_run(tmp_path):
    ev: list[str] = []
    result = run_with(make_config(tmp_path), ev, fail_off=True)
    assert ev.count("maintenance:off") == 1  # not retried: the error is recorded
    assert ev[-5:] == ["create:nas", "create:cloud", "prune:nas", "prune:cloud", "cleanup:"]
    assert result["ok"] is False and "maintenance mode may still be ON: off failed" in result["error"]
    assert result["destinations"]["nas"]["ok"] and result["destinations"]["nas"]["pruned"]


def test_a_failed_switch_off_in_full_mode_fails_the_run_after_archiving(tmp_path):
    ev: list[str] = []
    result = run_with(make_config(tmp_path, mode="full"), ev, fail_off=True)
    assert "create:cloud" in ev and "prune:nas" in ev
    assert result["ok"] is False and "may still be ON" in result["error"]


def test_a_dump_that_cannot_be_removed_fails_the_run(tmp_path, capsys):
    ev: list[str] = []
    result = run_with(make_config(tmp_path), ev, fail_cleanup=True)
    assert result["ok"] is False and result["error"] is None and result["cleanup_error"] == "cleanup failed"
    assert result["destinations"]["nas"]["ok"] is True
    assert "could not remove the database dump" in capsys.readouterr().err
    saved = json.loads((tmp_path / "state" / "backups" / "shop.run.json").read_text())
    assert saved["cleanup_error"] == "cleanup failed" and saved["ok"] is False


def test_the_archive_is_named_after_the_wait_for_the_lock(tmp_path):
    cfg = make_config(tmp_path)
    clock = [datetime(2026, 12, 10, 0, 0, tzinfo=UTC)]
    other = tmp_path / "state" / "backups" / "locks"
    other.mkdir(parents=True)
    held = (other / "nas.lock").open("a")
    fcntl.flock(held, fcntl.LOCK_EX)
    result: dict[str, Any] = {}
    done = threading.Thread(target=lambda: result.update(run_with(cfg, [], now=lambda: clock[0])))
    done.start()
    done.join(0.3)
    assert done.is_alive()  # waiting for the lock
    clock[0] = datetime(2026, 12, 10, 1, 0, tzinfo=UTC)
    held.close()
    done.join(5)
    assert result["destinations"]["nas"]["archive"] == "wordpress_shop_20261210T010000Z"


def test_one_failing_destination_does_not_stop_the_other(tmp_path):
    ev = []
    result = run_with(make_config(tmp_path), ev, fail_dest=("nas",))
    assert "create:cloud" in ev and "prune:nas" not in ev
    assert not result["ok"]
    assert result["destinations"]["nas"]["ok"] is False and result["destinations"]["cloud"]["ok"] is True


def test_a_failed_prune_does_not_fail_the_backup(tmp_path):
    result = run_with(make_config(tmp_path), [], fail_prune=("nas",))
    nas = result["destinations"]["nas"]
    assert result["ok"] is True and nas["ok"] is True
    assert nas["prune_error"] == "prune boom" and "pruned" not in nas


def test_the_lock_is_taken_before_maintenance_mode(tmp_path, monkeypatch):
    ev: list[str] = []
    real = backup.locked

    @backup.contextmanager
    def logged(state_dir, names):
        ev.append("lock")
        with real(state_dir, names):
            yield
        ev.append("unlock")

    monkeypatch.setattr(backup, "locked", logged)
    run_with(make_config(tmp_path), ev)
    assert ev[0] == "lock" and ev[1] == "maintenance:status" and ev[-1] == "unlock"
    assert ev.index("lock") < ev.index("maintenance:on") < ev.index("unlock")


def test_an_unexpected_error_leaves_a_failed_record_and_releases_the_site(tmp_path):
    ev: list[str] = []
    cfg = make_config(tmp_path, mode="full")
    result = run_with(cfg, ev, create_error=json.JSONDecodeError("bad output", "", 0))
    assert result["ok"] is False and "JSONDecodeError" in result["error"]
    assert ev[-2:] == ["maintenance:off", "cleanup:"]
    saved = json.loads((tmp_path / "state" / "backups" / "shop.run.json").read_text())
    assert saved["ok"] is False and saved["error"] == result["error"] and "finished" in saved


def test_run_exits_1_and_records_when_a_site_fails_unexpectedly(tmp_path, monkeypatch, capsys):
    from muelle import backup_inventory

    cfg = make_config(tmp_path, dests=("nas",))
    ev: list[str] = []
    real = backup.run_site

    def request(site, action, params=None):
        ev.append(action)
        return {"active": False} if action == "maintenance" else {}

    store = FakeStore(ev, "nas", create_error=ValueError("not json"))
    monkeypatch.setattr(backup, "run_site", lambda c, n, s: real(c, n, s, request=request))
    monkeypatch.setattr(backup_inventory, "refresh", lambda *a, **k: {})
    monkeypatch.setattr(backup_inventory, "refresh_repositories", lambda *a, **k: False)
    assert backup.run(cfg, cast("Any", {"nas": store})) == 1
    assert "shop: FAILED" in capsys.readouterr().err
    assert json.loads((tmp_path / "state" / "backups" / "shop.run.json").read_text())["ok"] is False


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


def test_make_stores_with_a_passphrase_and_a_key(tmp_path):
    cfg = make_config(tmp_path, dests=("nas",), passphrase=True, ssh_key=True)
    cred = tmp_path / "cred"
    (store,) = backup.make_stores(cfg, cred).values()
    assert isinstance(store, BorgStore)
    assert store.env == {
        "BORG_PASSCOMMAND": f"cat {cred}/pass-nas",
        "BORG_RSH": f"ssh -i {cred}/key-nas -o IdentitiesOnly=yes -o BatchMode=yes",
    }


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


def test_a_stamp_that_cannot_be_read_counts_as_never_compacted(tmp_path):
    cfg = make_config(tmp_path)
    day = datetime(2026, 12, 10, tzinfo=UTC)
    path = tmp_path / "state" / "backups" / "_compact.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    for content in ('{"nas": "not a time"}', '{"nas": 7}', '["nas"]', "not json"):
        path.write_text(content)
        ev: list[str] = []
        assert backup._compact(cfg, cast("Any", {"nas": CompactStore(ev, "nas")}), now=lambda: day) == 0
        assert ev == ["compact:nas"]
        assert json.loads(path.read_text()) == {"nas": "20261210T000000Z"}  # rewritten


def test_run_refreshes_the_repositories_after_compaction(tmp_path, monkeypatch):
    cfg = make_config(tmp_path, dests=("nas",))
    ev: list[str] = []
    monkeypatch.setattr(
        backup, "run_site", lambda c, n, s: {"ok": True, "destinations": {"nas": {"ok": True, "pruned": True}}}
    )
    monkeypatch.setattr(backup, "_compact", lambda c, s: ev.append("compact") or 0)
    monkeypatch.setattr("muelle.backup_inventory.refresh", lambda *a, **k: {})
    monkeypatch.setattr(
        "muelle.backup_inventory.refresh_repositories", lambda *a, **k: ev.append("repositories") or False
    )
    assert backup.run(cfg, cast("Any", {"nas": object()})) == 0
    assert ev == ["compact", "repositories"]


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
    assert backup.delete_orphan(cfg, stores, "wordpress_shop") == 1  # configured site: refused
    assert backup.delete_orphan(cfg, stores, "wordpress_nothing") == 1  # matches nothing: refused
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
