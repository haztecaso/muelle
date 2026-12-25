import dataclasses
from pathlib import Path
from typing import Any

import pytest

from muelle.config import Config
from muelle.sites import ConfigError, Deploy, StaticSite, usage
from muelle.wordpress import WordPressSite


def raw(config: Config, sites: dict[str, Any]) -> dict[str, Any]:
    fields = {f.name: getattr(config, f.name) for f in dataclasses.fields(config)}
    return fields | {
        "base_dir": str(config.base_dir),
        "state_dir": str(config.state_dir),
        "sites": sites,
        "site_helper": dataclasses.asdict(config.site_helper),
    }


def test_the_site_helper_limits_default_and_are_read(config: Config) -> None:
    assert (config.site_helper.timeout_sec, config.site_helper.dump_timeout_sec) == (120, 3600)
    data = raw(config, {}) | {"site_helper": {"timeout_sec": 30, "dump_timeout_sec": 90}}
    read = Config.from_json(data).site_helper
    assert (read.timeout_sec, read.dump_timeout_sec) == (30, 90)
    with pytest.raises(ConfigError, match="site_helper"):
        Config.from_json(raw(config, {}) | {"site_helper": {"timeout": 1}})


DEPLOY: dict[str, Any] = {"repo": "o/r", "envs": ["prod"], "artifact_url_prefix": "p"}
STATIC: dict[str, Any] = {
    "kind": "static",
    "domain": "x.test",
    "prod_url": "https://x.test",
    "capabilities": ["deploy", "inventory"],
    "deploy": DEPLOY,
    "helper": None,
}
WORDPRESS: dict[str, Any] = {
    "kind": "wordpress",
    "domain": "wp.test",
    "prod_url": "https://wp.test",
    "capabilities": ["inventory"],
    "deploy": None,
    "helper": {"user": "wpwp", "socket": "/run/muelle/site/wp.sock"},
    "root": "/var/www/wordpress/wp.test",
    "app_name": "wpwp",
}


def test_kinds_get_their_class(config: Config) -> None:
    c = Config.from_json(raw(config, {"x": STATIC, "wp": WORDPRESS}))
    assert isinstance(c.sites["x"], StaticSite)
    wp = c.sites["wp"]
    assert isinstance(wp, WordPressSite)
    assert wp.root == Path("/var/www/wordpress/wp.test")
    assert wp.helper is not None and wp.helper.socket == Path("/run/muelle/site/wp.sock")
    assert c.sites["x"].deploy == Deploy(repo="o/r", envs=("prod",), artifact_url_prefix="p")
    assert c.sites["x"].capabilities == ("deploy", "inventory")


def test_deployable_and_inventoried(config: Config) -> None:
    c = Config.from_json(raw(config, {"x": STATIC, "wp": WORDPRESS}))
    assert list(c.deployable) == ["x"]
    assert list(c.inventoried) == ["x", "wp"]
    assert c.deploy("x").repo == "o/r"
    with pytest.raises(KeyError):
        c.deploy("wp")


def test_unknown_kind(config: Config) -> None:
    with pytest.raises(ConfigError, match=r"sites.x: unknown kind 'node'"):
        Config.from_json(raw(config, {"x": STATIC | {"kind": "node"}}))


def test_unknown_and_missing_keys(config: Config) -> None:
    with pytest.raises(ConfigError, match=r"sites.x: unknown keys \['root'\]"):
        Config.from_json(raw(config, {"x": STATIC | {"root": "/r"}}))
    no_root = {k: v for k, v in WORDPRESS.items() if k != "root"}
    with pytest.raises(ConfigError, match=r"sites.wp: missing keys \['root'\]"):
        Config.from_json(raw(config, {"wp": no_root}))
    with pytest.raises(ConfigError, match=r"sites.x.deploy: missing keys \['repo'\]"):
        Config.from_json(raw(config, {"x": STATIC | {"deploy": {"envs": [], "artifact_url_prefix": "p"}}}))
    with pytest.raises(ConfigError, match=r"config: unknown keys \['extra'\]"):
        Config.from_json(raw(config, {}) | {"extra": 1})


def test_prod_branches_null_stays_none(config: Config) -> None:
    site = STATIC | {"deploy": DEPLOY | {"prod_branches": None}}
    assert Config.from_json(raw(config, {"x": site})).deploy("x").prod_branches is None
    site = STATIC | {"deploy": DEPLOY | {"prod_branches": ["a"]}}
    assert Config.from_json(raw(config, {"x": site})).deploy("x").prod_branches == ("a",)


def test_load_reports_config_errors(config: Config, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "bad.json"
    path.write_text('{"sites": {}}')
    monkeypatch.setenv("MUELLE_CONFIG", str(path))
    with pytest.raises(SystemExit, match="config: missing keys"):
        Config.load()


def test_usage_counts_regular_files_only(tmp_path: Path) -> None:
    (tmp_path / "d").mkdir()
    (tmp_path / "d" / "a").write_text("12345")
    (tmp_path / "b").write_text("123")
    (tmp_path / "link").symlink_to(tmp_path / "d")
    assert usage(tmp_path) == (8, 2)
    assert usage(tmp_path / "missing") == (0, 0)


def test_backups_default_to_none(config: Config) -> None:
    assert config.backups is None
    assert config.backed_up == {}


def test_backups_section_loads(config: Config) -> None:
    backups = {
        "destinations": {
            "nas": {"repo": "ssh://u@nas.test/./r", "prune": "host", "passphrase": False, "ssh_key": True}
        },
        "retention": {"within": "1d", "daily": 7, "weekly": 4, "monthly": 12, "yearly": 0},
        "stale_after_hours": 36,
        "compact_every_days": 7,
    }
    wp = WORDPRESS | {"capabilities": ["inventory", "backup"]}
    c = Config.from_json(raw(config, {"wp": wp}) | {"backups": backups})
    assert c.backups is not None and c.backups.destinations["nas"].prune == "host"
    assert list(c.backed_up) == ["wp"]
