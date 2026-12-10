import dataclasses
import json
from typing import Any

import pytest
from helpers import with_deploy
from test_index import deployed

from muelle import helper, inventory
from muelle.config import Config


def test_static_inventory(config: Config) -> None:
    config = with_deploy(config, "demo", preview_ttl_days=30)
    deployed(config, "demo", "prod", "prod", "main", "2026-01-02T00:00:00Z")
    deployed(config, "demo", "aaaaaaaa", "preview", "feat/x", "2026-01-01T00:00:00Z")
    (config.base_dir / "demo" / "prod" / "releases" / "x" / "index.html").write_text("hello")
    config.state.write_job("j1", site="demo", action="deploy")
    config.state.write_status("j1", "success", "done")

    inv = inventory.collect(config, "demo")

    assert inv["site"] == "demo" and inv["kind"] == "static"
    assert inv["generated_at"].endswith("Z")
    prod, preview = inv["slots"]
    assert prod["slot"] == "prod" and prod["branch"] == "main" and prod["current"] == "x"
    assert prod["releases"] == 1 and prod["files"] == 1 and prod["disk_bytes"] >= 5
    assert "expires_at" not in prod
    assert preview["expires_at"] == "2026-01-31T00:00:00Z"
    assert inv["previews"] == 1
    assert inv["disk_bytes"] >= prod["disk_bytes"]
    assert inv["last_job"]["id"] == "j1" and inv["last_job"]["state"] == "success"


def test_static_inventory_of_an_empty_site(config: Config) -> None:
    inv = inventory.collect(config, "prodonly")
    assert (inv["slots"], inv["previews"], inv["disk_bytes"], inv["last_job"]) == ([], 0, 0, None)


def test_wordpress_inventory_goes_through_the_helper(config: Config, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, str]] = []

    def fake(site: Any, action: str, params: Any = None) -> dict[str, Any]:
        calls.append((site.name, action))
        return {"core": {"version": "6.9.1"}}

    monkeypatch.setattr(helper, "request", fake)
    inv = inventory.collect(config, "blog")
    assert calls == [("blog", "inventory")]
    assert inv["kind"] == "wordpress" and inv["core"] == {"version": "6.9.1"}


def test_unreachable_helper_is_reported(config: Config) -> None:
    inv = inventory.collect(config, "blog")
    assert "cannot reach the helper of blog" in inv["error"]


def test_cache(config: Config) -> None:
    first = inventory.get(config, "demo")
    path = config.state_dir / "inventory" / "demo.json"
    assert json.loads(path.read_text()) == first
    path.write_text(json.dumps(first | {"marker": 1}))
    assert inventory.get(config, "demo")["marker"] == 1
    assert "marker" not in inventory.get(config, "demo", fresh=True)


def test_sites_without_the_capability_are_refused(config: Config) -> None:
    demo = dataclasses.replace(config.sites["demo"], capabilities=("deploy",))
    config = dataclasses.replace(config, sites=config.sites | {"demo": demo})
    with pytest.raises(inventory.InventoryError, match="demo has no inventory"):
        inventory.collect(config, "demo")
