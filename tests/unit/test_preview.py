from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from muelle import preview
from muelle.preview import Layout, Params
from muelle.preview_config import PreviewConfig
from muelle.sites import ActionError

ARCHIVE = "wordpress_blog_20261211T043730Z"


@pytest.fixture
def cfg(tmp_path: Path) -> PreviewConfig:
    return PreviewConfig(
        executor="local", scratch_dir=tmp_path / "scratch", run_dir=tmp_path / "run", socket=tmp_path / "p.sock",
        user="muelle-preview", web_group="nginx", default_ttl=3600, max_ttl=86400, max_previews=2,
        mariadb=Path("/nix/store/mariadb"), php=Path("/nix/store/php"), php_ini=Path("/nix/store/php.ini"),
        nginx=Path("/nix/store/nginx"),
    )  # fmt: skip


def raw(**over: Any) -> dict[str, Any]:
    return {
        "site": "blog", "archive": ARCHIVE, "destination": "nas", "root": "/var/www/blog",
        "dump_dir": "/var/lib/muelle-backup-dumps/blog", "public_host": "blog-deba29.muelle.test",
        "origin_host": "blog.test", "ttl": 3600,
    } | over  # fmt: skip


def test_label_is_the_site_and_a_hash_of_the_archive() -> None:
    assert preview.label_for("blog", ARCHIVE) == "blog-deba29"
    assert preview.label_for("blog", ARCHIVE) == preview.label_for("blog", ARCHIVE)  # the same URL every time
    assert preview.label_for("blog", "wordpress_blog_20261211T043731Z") != "blog-deba29"
    assert preview.LABEL.fullmatch("my-blog-deba29") and not preview.LABEL.fullmatch("blog")


@pytest.mark.parametrize(
    ("site", "archive"),
    [
        ("other", ARCHIVE),  # an archive of another site
        ("blog", "static_blog_20261211T043730Z"),  # kind without previews
        ("blog", "wordpress_blog_20261211"),
        ("blog", "wordpress_blog_20261211T043730Z; rm -rf /"),
        ("a" * 60, f"wordpress_{'a' * 60}_20261211T043730Z"),  # label over 63 characters
    ],
)
def test_label_refuses(site: str, archive: str) -> None:
    with pytest.raises(ActionError):
        preview.label_for(site, archive)


def test_params_validate(cfg: PreviewConfig) -> None:
    p = Params.validate(raw(), cfg, {"nas"})
    assert (p.label, p.root, p.ttl) == ("blog-deba29", Path("/var/www/blog"), 3600)


@pytest.mark.parametrize(
    "changes",
    [
        {"destination": "elsewhere"},
        {"root": "relative/path"},
        {"root": "/var/www/../../etc"},
        {"root": "/"},
        {"dump_dir": "/a/../b"},
        {"ttl": 10},
        {"ttl": 10**7},
        {"ttl": True},
        {"public_host": "evil.test"},
        {"public_host": "blog-deba29.x y"},
        {"origin_host": "a b"},
        {"site": 5},
    ],
)
def test_params_refuse(cfg: PreviewConfig, changes: dict[str, Any]) -> None:
    with pytest.raises(ActionError):
        Params.validate(raw(**changes), cfg, {"nas"})


def test_params_refuse_extra_and_missing_keys(cfg: PreviewConfig) -> None:
    with pytest.raises(ActionError, match="exactly"):
        Params.validate(raw() | {"command": "x"}, cfg, {"nas"})
    with pytest.raises(ActionError, match="exactly"):
        Params.validate({}, cfg, {"nas"})


def test_prelude_goes_first_and_quotes(cfg: PreviewConfig) -> None:
    params = Params.validate(raw(), cfg, {"nas"})
    layout = Layout(cfg, params.label)
    prelude = preview.wp_prelude(params, layout)
    assert f"define('DB_HOST', 'localhost:{layout.db_socket}');" in prelude
    assert "define('WP_HOME', 'https://blog-deba29.muelle.test');" in prelude
    assert "define('DISALLOW_FILE_MODS', true);" in prelude
    # the original's redefinitions are not logged on every request, and only until the must-use plugin loads
    assert preview.QUIET_REDEFINES in prelude and preview.MU_PLUGIN.count("restore_error_handler();") == 1
    out = preview.with_prelude("<?php\ndefine('DB_NAME', 'wp');\n", prelude)
    assert out.startswith("<?php\n// muelle preview prelude\n")
    assert out.endswith("define('DB_NAME', 'wp');\n")
    with pytest.raises(ActionError):
        preview.with_prelude("not php", prelude)


def test_db_name() -> None:
    assert preview.db_name("<?php\ndefine( 'DB_NAME', 'wp_blog' );\n") == "wp_blog"
    assert preview.db_name('define("DB_NAME","x")') == "x"
    with pytest.raises(ActionError):
        preview.db_name("define('DB_NAME', $name);")


def test_record_view_computes_remaining_when_read(cfg: PreviewConfig) -> None:
    params = Params.validate(raw(), cfg, {"nas"})
    t0 = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)
    record = preview.new_record(params, "ready", t0)
    assert record.expires == "2026-12-11T13:00:00Z"
    assert record.view(t0)["remaining"] == 3600
    later = record.view(datetime(2026, 12, 11, 12, 59, tzinfo=UTC))
    assert (later["remaining"], later["expired"]) == (60, False)
    assert record.view(datetime(2026, 12, 11, 14, 0, tzinfo=UTC))["expired"] is True


def test_generated_configs_only_use_the_layout(cfg: PreviewConfig) -> None:
    params = Params.validate(raw(), cfg, {"nas"})
    layout = Layout(cfg, params.label)
    nginx = preview.nginx_conf(params, layout)
    assert f"listen unix:{layout.web_socket};" in nginx
    assert f"root {layout.merged};" in nginx
    assert "add_header X-Muelle-Origin blog.test always;" in nginx
    fpm = preview.fpm_conf(layout)
    assert f"listen = {layout.php_socket}" in fpm and "allow_url_fopen] = off" in fpm
    mariadbd = preview.mariadbd_command(layout)
    assert {"--skip-networking", "--skip-grant-tables", f"--socket={layout.db_socket}"} <= set(mariadbd)
