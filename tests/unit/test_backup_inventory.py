import json
from datetime import UTC, datetime, timedelta
from typing import Any, cast

from helpers import make_config

from muelle import backup_inventory as inv
from muelle.store import BorgError


class Store:
    def __init__(self, names, fail=False):
        self.names, self.fail = names, fail

    def list(self, glob):
        if self.fail:
            raise BorgError("unreachable")
        return [{"name": n, "start": "x"} for n in self.names]

    def archive_info(self, name):
        return {
            "name": name,
            "stats": {"original_size": 100, "compressed_size": 50, "deduplicated_size": 10, "nfiles": 7},
        }

    def repo_info(self):
        return {"cache": {"stats": {"total_size": 1000, "unique_csize": 40}}}


def stores(**by_name: Store) -> dict[str, Any]:
    return cast("dict[str, Any]", by_name)


NOW = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
LAST = "wordpress_shop_20261210T060000Z"


def at(when: datetime):
    return lambda: when


def seen(cfg, when, **kw):
    """`muelle backups` as of WHEN for site shop."""
    return inv.read_view(cfg, "shop", when)


def test_the_view_reports_last_archive_age_and_size(tmp_path):
    cfg = make_config(tmp_path, dests=("nas",))
    inv.refresh(cfg, "shop", stores(nas=Store(["wordpress_shop_20261209T120000Z", LAST])), at(NOW))
    out = seen(cfg, NOW)
    d = out["destinations"]["nas"]
    assert d["archives"] == 2 and d["last"] == LAST and d["last_time"] == "2026-12-10T06:00:00Z"
    assert d["age_seconds"] == 6 * 3600 and d["stale"] is False
    assert d["size"] == {"original": 100, "compressed": 50, "deduplicated": 10}
    assert out["stale"] is False and out["cache"]["fresh"] is True


def test_age_and_stale_move_with_the_clock_not_with_the_refresh(tmp_path):
    # backups stop: the inventory is refreshed once and never again
    cfg = make_config(tmp_path, dests=("nas",))
    inv.refresh(cfg, "shop", stores(nas=Store([LAST])), at(NOW))
    later = NOW + timedelta(hours=40)  # the archive is then 46 h old, staleAfterHours is 36
    out = seen(cfg, later)
    assert out["destinations"]["nas"]["age_seconds"] == 46 * 3600
    assert out["destinations"]["nas"]["stale"] is True and out["stale"] is True
    assert seen(cfg, NOW + timedelta(hours=20))["stale"] is False  # 26 h old: still fine


def test_an_inventory_nobody_refreshes_is_unknown_not_good(tmp_path):
    cfg = make_config(tmp_path, dests=("nas",))
    inv.refresh(cfg, "shop", stores(nas=Store([LAST])), at(NOW))
    out = seen(cfg, NOW + timedelta(hours=27))  # the archive is 33 h old (< 36) but the cache is 27 h old
    assert out["destinations"]["nas"]["stale"] is False
    assert out["cache"]["fresh"] is False and out["stale"] is True


def test_a_site_without_an_inventory_is_stale(tmp_path):
    out = seen(make_config(tmp_path, dests=("nas",)), NOW)
    assert out["cache"]["generated_at"] is None and out["stale"] is True and out["destinations"] == {}


def test_old_or_missing_backups_are_stale(tmp_path):
    cfg = make_config(tmp_path, dests=("nas", "cloud"))
    inv.refresh(cfg, "shop", stores(nas=Store(["wordpress_shop_20261208T060000Z"]), cloud=Store([])), at(NOW))
    out = seen(cfg, NOW)
    assert out["destinations"]["nas"]["stale"] and out["destinations"]["cloud"]["stale"] and out["stale"]


def test_an_unreachable_destination_is_reported_not_raised(tmp_path):
    cfg = make_config(tmp_path, dests=("nas",))
    inv.refresh(cfg, "shop", stores(nas=Store([], fail=True)), at(NOW))
    out = seen(cfg, NOW)
    assert out["destinations"]["nas"]["error"] == "unreachable" and out["stale"]


def test_an_unreadable_destination_keeps_its_last_good_facts_next_to_the_error(tmp_path):
    cfg = make_config(tmp_path, dests=("nas", "cloud"))
    inv.refresh(cfg, "shop", stores(nas=Store([LAST]), cloud=Store([LAST])), at(NOW))
    later = NOW + timedelta(hours=2)
    inv.refresh(cfg, "shop", stores(nas=Store([], fail=True), cloud=Store([LAST])), at(later))
    out = seen(cfg, later)["destinations"]
    nas = out["nas"]
    assert nas["error"] == "unreachable" and nas["archives"] == 1 and nas["last"] == LAST
    assert nas["last_time"] == "2026-12-10T06:00:00Z" and nas["size"]["deduplicated"] == 10
    assert nas["stale"] is True and nas["age_seconds"] == 8 * 3600
    assert "error" not in out["cloud"] and out["cloud"]["stale"] is False  # the other one is unaffected
    # recovering drops the error
    inv.refresh(cfg, "shop", stores(nas=Store([LAST]), cloud=Store([LAST])), at(later))
    assert "error" not in seen(cfg, later)["destinations"]["nas"]


def test_a_destination_that_was_never_read_has_the_error_and_no_facts(tmp_path):
    cfg = make_config(tmp_path, dests=("nas",))
    inv.refresh(cfg, "shop", stores(nas=Store([], fail=True)), at(NOW))
    nas = seen(cfg, NOW)["destinations"]["nas"]
    assert nas == {"error": "unreachable", "stale": True}


def test_last_run_is_read_from_the_run_record_not_copied(tmp_path):
    cfg = make_config(tmp_path, dests=("nas",))
    (tmp_path / "state" / "backups").mkdir(parents=True)
    inv.refresh(cfg, "shop", stores(nas=Store([LAST])), at(NOW))
    assert seen(cfg, NOW)["last_run"] is None
    (tmp_path / "state" / "backups" / "shop.run.json").write_text(json.dumps({"ok": False, "error": "x"}))
    assert seen(cfg, NOW)["last_run"] == {"ok": False, "error": "x"}  # no refresh in between


def test_names_that_do_not_match_the_site_exactly_are_ignored(tmp_path):
    cfg = make_config(tmp_path, dests=("nas",))
    names = [
        "wordpress_shop_20261210T060000Z",
        "wordpress_shop_2026121XT060000Z",
        "wordpress_shop_20261211T060000Z.checkpoint",
    ]
    d = inv.collect(cfg, "shop", stores(nas=Store(names)))["destinations"]["nas"]
    assert d["archives"] == 1 and d["last"] == LAST


def test_orphans_are_muelle_named_archives_of_unknown_sites(tmp_path):
    cfg = make_config(tmp_path, dests=("nas",))
    names = [
        "wordpress_shop_20261210T060000Z",  # configured
        "wordpress_old_20261201T060000Z",
        "wordpress_old_20261202T060000Z",
        "other_20261201T060000Z",  # not muelle's
        "wordpress_old_20261201T060000Z.checkpoint",
        "wordpress_x_y_20261201T060000Z",
    ]
    assert inv.orphans(cfg, cast("Any", Store(names))) == {"wordpress_old": sorted(names[1:3])}


def test_orphans_are_in_the_repositories_cache(tmp_path):
    cfg = make_config(tmp_path, dests=("nas",))
    inv.refresh_all(cfg, stores(nas=Store(["wordpress_old_20261201T060000Z"])), at(NOW))
    repo = inv.read_repositories(cfg, NOW)["nas"]
    assert repo["total_size"] == 1000 and repo["deduplicated_size"] == 40
    assert repo["orphans"] == {"wordpress_old": {"archives": 1, "last": "wordpress_old_20261201T060000Z"}}
    assert repo["cache"]["fresh"] is True


def test_a_failing_repo_info_still_refreshes_the_orphans_and_keeps_the_sizes(tmp_path):
    cfg = make_config(tmp_path, dests=("nas",))
    inv.refresh_all(cfg, stores(nas=Store([LAST])), at(NOW))

    class NoInfo(Store):
        def repo_info(self):
            raise BorgError("no info")

    later = NOW + timedelta(hours=3)
    assert inv.refresh_all(cfg, stores(nas=NoInfo([LAST, "wordpress_old_20261201T060000Z"])), at(later)) == 1
    repo = inv.read_repositories(cfg, later)["nas"]
    assert repo["total_size"] == 1000 and repo["cache"]["error"] == "no info"
    assert repo["orphans"] == {"wordpress_old": {"archives": 1, "last": "wordpress_old_20261201T060000Z"}}
    assert repo["orphans_cache"]["error"] is None and repo["orphans_cache"]["generated_at"] == "2026-12-10T15:00:00Z"


def test_a_failing_list_keeps_the_old_orphans_and_the_new_sizes(tmp_path):
    cfg = make_config(tmp_path, dests=("nas",))
    inv.refresh_all(cfg, stores(nas=Store([LAST, "wordpress_old_20261201T060000Z"])), at(NOW))

    class NoList(Store):
        def list(self, glob):
            raise BorgError("no list")

        def repo_info(self):
            return {"cache": {"stats": {"total_size": 2000, "unique_csize": 80}}}

    later = NOW + timedelta(hours=3)
    assert inv.refresh_repositories(cfg, stores(nas=NoList([])), at(later)) is True
    repo = inv.read_repositories(cfg, later)["nas"]
    assert repo["total_size"] == 2000 and repo["cache"]["error"] is None
    assert list(repo["orphans"]) == ["wordpress_old"] and repo["orphans_cache"]["error"] == "no list"
    assert repo["orphans_cache"]["generated_at"] == "2026-12-10T12:00:00Z"


def test_a_failed_refresh_of_a_repository_keeps_the_last_sizes(tmp_path):
    cfg = make_config(tmp_path, dests=("nas",))
    inv.refresh_all(cfg, stores(nas=Store([LAST])), at(NOW))

    class Broken(Store):
        def repo_info(self):
            raise BorgError("unreachable")

    later = NOW + timedelta(hours=3)
    assert inv.refresh_all(cfg, stores(nas=Broken([LAST])), at(later)) == 1
    repo = inv.read_repositories(cfg, later)["nas"]
    assert repo["total_size"] == 1000 and repo["cache"]["error"] == "unreachable"
    assert repo["cache"]["generated_at"] == "2026-12-10T12:00:00Z" and repo["cache"]["fresh"] is True


def test_refresh_all_drops_what_no_longer_exists(tmp_path):
    cfg = make_config(tmp_path, dests=("nas",))
    backups = tmp_path / "state" / "backups"
    (backups / "inventory").mkdir(parents=True)
    (backups / "repositories").mkdir(parents=True)
    (backups / "orphans").mkdir(parents=True)
    for gone in (
        backups / "inventory" / "removed.json",
        backups / "repositories" / "old-dest.json",
        backups / "orphans" / "old-dest.json",
    ):
        gone.write_text("{}")
    legacy = [backups / "shop.json", backups / "_destinations.json"]
    for f in legacy:
        f.write_text("{}")
    inv.refresh_all(cfg, stores(nas=Store([LAST])), at(NOW))
    assert sorted(p.name for p in (backups / "inventory").iterdir()) == ["shop.json"]
    assert sorted(p.name for p in (backups / "repositories").iterdir()) == ["nas.json"]
    assert sorted(p.name for p in (backups / "orphans").iterdir()) == ["nas.json"]
    assert not any(f.exists() for f in legacy)
