import dataclasses
from datetime import UTC, datetime, timedelta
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

    inv = inventory.get(config, "demo")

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
    inv = inventory.get(config, "prodonly")
    assert (inv["slots"], inv["previews"], inv["disk_bytes"], inv["last_job"]) == ([], 0, 0, None)


def helper_returning(monkeypatch: pytest.MonkeyPatch, calls: list[tuple[str, str]], core: str = "6.9.1") -> None:
    def fake(site: Any, action: str, params: Any = None) -> dict[str, Any]:
        calls.append((site.name, action))
        return {"core": {"version": core}}

    monkeypatch.setattr(helper, "request", fake)


T0 = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)


def test_wordpress_inventory_goes_through_the_helper(config: Config, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, str]] = []
    helper_returning(monkeypatch, calls)
    inv = inventory.get(config, "blog", clock=lambda: T0)
    assert calls == [("blog", "inventory")]
    assert inv["kind"] == "wordpress" and inv["core"] == {"version": "6.9.1"}
    assert inv["generated_at"] == "2026-12-10T12:00:00Z" and inv["cache"]["fresh"] is True


def test_static_inventory_is_not_cached(config: Config) -> None:
    first = inventory.get(config, "demo")
    assert "cache" not in first and not (config.state_dir / "inventory" / "demo.json").exists()
    deployed(config, "demo", "prod", "prod", "main", "2026-01-02T00:00:00Z")
    assert len(inventory.get(config, "demo")["slots"]) == 1  # no refresh needed to see it


def test_a_cached_inventory_is_read_until_it_is_too_old_or_refreshed(
    config: Config, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[str, str]] = []
    helper_returning(monkeypatch, calls)
    inventory.get(config, "blog", clock=lambda: T0)
    inventory.get(config, "blog", clock=lambda: T0 + timedelta(hours=26))
    assert len(calls) == 1  # still fresh: read
    inv = inventory.get(config, "blog", clock=lambda: T0 + timedelta(hours=26, seconds=1))
    assert len(calls) == 2 and inv["cache"]["age_seconds"] == 0  # too old: collected again
    inventory.get(config, "blog", fresh=True, clock=lambda: T0 + timedelta(hours=27))
    assert len(calls) == 3


def test_unreachable_helper_is_reported(config: Config) -> None:
    inv = inventory.get(config, "blog", clock=lambda: T0)
    assert "cannot reach the helper of blog" in inv["error"]
    assert inv["cache"]["fresh"] is False and inv["generated_at"] is None


def test_a_failing_refresh_keeps_the_last_good_inventory(config: Config, monkeypatch: pytest.MonkeyPatch) -> None:
    helper_returning(monkeypatch, [])
    inventory.get(config, "blog", clock=lambda: T0)
    monkeypatch.undo()  # the helper is gone again
    later = T0 + timedelta(hours=3)
    inv = inventory.get(config, "blog", fresh=True, clock=lambda: later)
    assert inv["core"] == {"version": "6.9.1"} and "cannot reach the helper" in inv["error"]
    assert inv["generated_at"] == "2026-12-10T12:00:00Z" and inv["cache"]["attempted_at"] == "2026-12-10T15:00:00Z"
    assert inv["cache"]["age_seconds"] == 3 * 3600 and inv["cache"]["fresh"] is True


def test_sites_without_the_capability_are_refused(config: Config) -> None:
    demo = dataclasses.replace(config.sites["demo"], capabilities=("deploy",))
    config = dataclasses.replace(config, sites=config.sites | {"demo": demo})
    with pytest.raises(inventory.InventoryError, match="demo has no inventory"):
        inventory.get(config, "demo")
