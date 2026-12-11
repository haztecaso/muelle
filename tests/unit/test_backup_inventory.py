import json
from datetime import UTC, datetime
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


def test_collect_reports_last_archive_age_and_size(tmp_path):
    cfg = make_config(tmp_path, dests=("nas",))
    out = inv.collect(
        cfg, "shop", stores(nas=Store(["wordpress_shop_20261209T120000Z", "wordpress_shop_20261210T060000Z"])), now=NOW
    )
    d = out["destinations"]["nas"]
    assert d["archives"] == 2 and d["last"] == "wordpress_shop_20261210T060000Z"
    assert d["age_seconds"] == 6 * 3600 and d["stale"] is False
    assert d["size"] == {"original": 100, "compressed": 50, "deduplicated": 10}
    assert out["stale"] is False


def test_old_or_missing_backups_are_stale(tmp_path):
    cfg = make_config(tmp_path, dests=("nas", "cloud"))
    out = inv.collect(cfg, "shop", stores(nas=Store(["wordpress_shop_20261208T060000Z"]), cloud=Store([])), now=NOW)
    assert out["destinations"]["nas"]["stale"] and out["destinations"]["cloud"]["stale"] and out["stale"]


def test_an_unreachable_destination_is_reported_not_raised(tmp_path):
    cfg = make_config(tmp_path, dests=("nas",))
    out = inv.collect(cfg, "shop", stores(nas=Store([], fail=True)), now=NOW)
    assert out["destinations"]["nas"]["error"] == "unreachable" and out["stale"]


def test_last_run_is_included_and_refresh_caches(tmp_path):
    cfg = make_config(tmp_path, dests=("nas",))
    (tmp_path / "state" / "backups").mkdir(parents=True)
    (tmp_path / "state" / "backups" / "shop.run.json").write_text(json.dumps({"ok": False, "error": "x"}))
    out = inv.refresh(cfg, "shop", stores(nas=Store(["wordpress_shop_20261210T060000Z"])), now=NOW)
    assert out["last_run"] == {"ok": False, "error": "x"}
    assert inv.read(cfg, "shop") == out


def test_names_that_do_not_match_the_site_exactly_are_ignored(tmp_path):
    cfg = make_config(tmp_path, dests=("nas",))
    names = [
        "wordpress_shop_20261210T060000Z",
        "wordpress_shop_2026121XT060000Z",
        "wordpress_shop_20261211T060000Z.checkpoint",
    ]
    d = inv.collect(cfg, "shop", stores(nas=Store(names)), now=NOW)["destinations"]["nas"]
    assert d["archives"] == 1 and d["last"] == "wordpress_shop_20261210T060000Z"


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


def test_orphans_are_in_the_destinations_cache(tmp_path):
    cfg = make_config(tmp_path, dests=("nas",))
    (tmp_path / "state" / "backups").mkdir(parents=True)
    inv.refresh_all(cfg, stores(nas=Store(["wordpress_old_20261201T060000Z"])))
    saved = json.loads((tmp_path / "state" / "backups" / "_destinations.json").read_text())
    assert saved["destinations"]["nas"]["orphans"] == {
        "wordpress_old": {"archives": 1, "last": "wordpress_old_20261201T060000Z"}
    }
