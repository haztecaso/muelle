import os
from pathlib import Path
from typing import Any

import pytest

from muelle import wordpress
from muelle.config import Config
from muelle.sites import ActionError

FAKE_WP = """#!/bin/sh
# records the call, answers like wp-cli
echo "$@" >> "$WP_LOG"
# PHP notices land on stdout, before the command's output
if [ -n "$WP_NOISE" ]; then
  printf '\nDeprecated: Case statements followed by a semicolon in phar:///wp-cli.phar on line 369\n'
fi
shift 4  # global flags: --path=... --no-color --skip-plugins --skip-themes (checked by the test)
case "$*" in
  "core version") echo 6.9.1 ;;
  "core check-update --format=json") echo '[{"version":"6.9.2","update_type":"minor","package_url":"u"}]' ;;
  "plugin list --format=json --fields=name,status,version,update,update_version")
    echo '[{"name":"akismet","status":"active","version":"5.3","update":"none","update_version":""}]' ;;
  "theme list --format=json --fields=name,status,version,update,update_version")
    echo "Error: themes broken" >&2; exit 1 ;;
  "db size --size_format=b") echo 5865472 ;;
  "db export "*" --single-transaction --quick")
    [ -n "$WP_FAIL_EXPORT" ] && { echo "Error: boom" >&2; exit 1; }
    echo "-- dump" > "$3" ;;
  "maintenance-mode status") echo "Maintenance mode is not active." ;;
  "maintenance-mode activate") echo "Success: Activated Maintenance mode." ;;
  "maintenance-mode deactivate") echo "Success: Deactivated Maintenance mode." ;;
  "core verify-checksums") echo "Success: WordPress installation verifies against checksums." ;;
  *) echo "unexpected: $*" >&2; exit 2 ;;
esac
"""


@pytest.fixture
def wp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    exe = bin_dir / "wp"
    exe.write_text(FAKE_WP)
    exe.chmod(0o755)
    log = tmp_path / "wp.log"
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("WP_LOG", str(log))
    return log


def test_inventory(config: Config, wp: Path) -> None:
    site = config.sites["blog"]
    assert isinstance(site, wordpress.WordPressSite)
    site.root.mkdir()
    (site.root / "index.php").write_text("<?php")
    inv = wordpress.inventory(site, {})
    assert inv["core"] == {
        "version": "6.9.1",
        "updates": [{"version": "6.9.2", "update_type": "minor", "package_url": "u"}],
    }
    assert inv["plugins"]["items"][0]["name"] == "akismet"
    assert inv["themes"] == {"error": "Error: themes broken"}
    assert inv["db"] == {"bytes": 5865472}
    assert inv["disk"] == {"bytes": 5, "files": 1}
    assert inv["checksums"] == {"ok": True, "output": "Success: WordPress installation verifies against checksums."}
    first = wp.read_text().splitlines()[0].split()
    assert first[:4] == [f"--path={site.root}", "--no-color", "--skip-plugins", "--skip-themes"]


def test_non_json_output_is_an_empty_list() -> None:
    # wp-cli prints a success line instead of JSON when there is nothing to update
    assert wordpress._parse_list("Success: WordPress is at the latest version.") == []
    assert wordpress._parse_list('[{"a": 1}]') == [{"a": 1}]


def test_inventory_takes_no_params(config: Config) -> None:
    site = config.sites["blog"]
    assert isinstance(site, wordpress.WordPressSite)
    with pytest.raises(ActionError, match="inventory takes no params"):
        wordpress.inventory(site, {"x": 1})


def test_missing_wp_cli(config: Config, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PATH", "/nonexistent")
    site = config.sites["blog"]
    assert isinstance(site, wordpress.WordPressSite)
    assert wordpress.inventory(site, {})["core"] == {"error": "wp-cli not found on PATH"}


def test_actions_whitelist() -> None:
    assert set(wordpress.ACTIONS) == {"inventory", "maintenance", "dump", "cleanup"}


def test_php_notices_on_stdout_go_to_stderr(
    config: Config, wp: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("WP_NOISE", "1")
    site = config.sites["blog"]
    assert isinstance(site, wordpress.WordPressSite)
    inv = wordpress.inventory(site, {})
    assert inv["core"]["version"] == "6.9.1"
    assert inv["db"] == {"bytes": 5865472}
    assert inv["plugins"]["items"][0]["name"] == "akismet"
    assert "Deprecated: Case statements" in capsys.readouterr().err


BACKUP_SITE: dict[str, Any] = {
    "kind": "wordpress",
    "root": "/srv/w/a.test",
    "app_name": "wpa",
    "capabilities": ["backup"],
    "backup": {
        "maintenance_mode": "dump",
        "excludes": ["wp-content/cache"],
        "dump_dir": "/var/lib/muelle-backup-dumps/a",
    },
}


def test_site_with_backup() -> None:
    site = wordpress.WordPressSite.from_json("a", BACKUP_SITE)
    assert site.backup == wordpress.WordPressBackup(
        maintenance_mode="dump", excludes=("wp-content/cache",), dump_dir=Path("/var/lib/muelle-backup-dumps/a")
    )


def test_site_without_backup() -> None:
    assert wordpress.WordPressSite.from_json("a", {**BACKUP_SITE, "backup": None}).backup is None


def test_bad_maintenance_mode_is_refused() -> None:
    from muelle.sites import ConfigError

    bad = {**BACKUP_SITE, "backup": {**BACKUP_SITE["backup"], "maintenance_mode": "always"}}
    with pytest.raises(ConfigError, match="maintenance_mode"):
        wordpress.WordPressSite.from_json("a", bad)


def backup_site(tmp_path: Path) -> wordpress.WordPressSite:
    return wordpress.WordPressSite.from_json(
        "a",
        {
            "kind": "wordpress",
            "root": str(tmp_path / "root"),
            "app_name": "wpa",
            "backup": {"maintenance_mode": "dump", "excludes": [], "dump_dir": str(tmp_path / "dumps")},
        },
    )


def test_maintenance_actions(wp: Path, tmp_path: Path) -> None:
    site = backup_site(tmp_path)
    assert wordpress.maintenance(site, {"state": "status"}) == {"active": False}
    assert wordpress.maintenance(site, {"state": "on"}) == {"state": "on"}
    assert wordpress.maintenance(site, {"state": "off"}) == {"state": "off"}
    with pytest.raises(ActionError):
        wordpress.maintenance(site, {"state": "maybe"})
    with pytest.raises(ActionError):
        wordpress.maintenance(site, {})


def test_dump_and_cleanup(wp: Path, tmp_path: Path) -> None:
    site = backup_site(tmp_path)
    out = wordpress.dump_action(site, {})
    dest = tmp_path / "dumps" / "db.sql"
    assert out == {"path": str(dest), "bytes": dest.stat().st_size} and dest.read_text() == "-- dump\n"
    # wp-cli connects with the credentials of wp-config.php: the call has no database name or password
    assert "db export" in wp.read_text() and "--single-transaction" in wp.read_text()
    assert not dest.with_name("db.sql.tmp").exists()
    wordpress.cleanup(site, {})
    assert not dest.exists()


def test_cleanup_removes_a_partial_dump_too(tmp_path: Path) -> None:
    site = backup_site(tmp_path)
    (tmp_path / "dumps").mkdir()
    for name in ("db.sql", "db.sql.tmp"):
        (tmp_path / "dumps" / name).write_text("x")
    wordpress.cleanup(site, {})
    assert list((tmp_path / "dumps").iterdir()) == []


def test_a_failed_dump_leaves_nothing_and_keeps_the_previous_one(
    wp: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    site = backup_site(tmp_path)
    wordpress.dump_action(site, {})
    monkeypatch.setenv("WP_FAIL_EXPORT", "1")
    with pytest.raises(ActionError, match="database dump failed: Error: boom"):
        wordpress.dump_action(site, {})
    dump_dir = tmp_path / "dumps"
    assert (dump_dir / "db.sql").read_text() == "-- dump\n" and not (dump_dir / "db.sql.tmp").exists()


def test_backup_actions_refuse_a_site_without_backup() -> None:
    site = wordpress.WordPressSite.from_json(
        "a", {"kind": "wordpress", "root": "/r", "app_name": "wpa", "backup": None}
    )
    with pytest.raises(ActionError, match="not enabled"):
        wordpress.dump_action(site, {})
