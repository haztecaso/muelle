import io
import json
import os
from pathlib import Path

import pytest
from helpers import make_config
from test_index import deployed

from muelle import cli
from muelle.config import Config


def run(config: Config, *argv: str) -> tuple[int, str]:
    out = io.StringIO()
    code = cli.run(list(argv), config, out)
    return code, out.getvalue()


def host_statuses(config: Config) -> list[dict[str, str]]:
    paths = (config.state_dir / "status").glob("host-*.json")
    return [json.loads(p.read_text()) for p in paths]


def test_status_lists_slots(config: Config) -> None:
    deployed(config, "demo", "aaaaaaaa", "preview", "feat/x", "2026-01-01T00:00:00Z")
    deployed(config, "demo", "prod", "prod", "main", "2026-01-02T00:00:00Z")
    code, out = run(config, "status", "demo")
    assert code == 0
    lines = out.splitlines()
    assert lines[0] == "demo  https://demo.test"
    assert lines[2].split()[:4] == ["prod", "main", "x", "1"]
    assert lines[3].split()[:2] == ["aaaaaaaa", "feat/x"]
    assert lines[3].endswith("https://aaaaaaaa-demo.muelle.test")


def test_status_all_sites(config: Config) -> None:
    _, out = run(config, "status")
    assert "demo  https://demo.test\n  nothing deployed" in out
    assert "prodonly  https://prodonly.test" in out


def test_status_skips_sites_not_deployed(config: Config) -> None:
    _, out = run(config, "status")
    assert "blog" not in out


def test_deploy_commands_refuse_other_kinds(config: Config, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(config, "status", "blog")[0] == 1
    assert "site 'blog' (wordpress) is not deployed from CI" in capsys.readouterr().err


def test_unknown_site(config: Config, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(config, "status", "ghost")[0] == 1
    assert "unknown site 'ghost'" in capsys.readouterr().err


def test_releases_marks_current(config: Config) -> None:
    deployed(config, "demo", "prod", "prod", "main", "2026-01-01T00:00:00Z")
    old = config.base_dir / "demo" / "prod" / "releases" / "old"
    old.mkdir()
    os.utime(old, (0, 0))
    _, out = run(config, "releases", "demo", "prod")
    assert [line.split()[:2] for line in out.splitlines()] == [["*", "x"], ["old", "1970-01-01T00:00:00Z"]]


def test_releases_rejects_bad_slot(config: Config) -> None:
    assert run(config, "releases", "demo", "../etc")[0] == 1


def test_teardown_is_recorded(config: Config) -> None:
    deployed(config, "demo", "aaaaaaaa", "preview", "feat/x", "2026-01-01T00:00:00Z")
    deployed(config, "demo", "bbbbbbbb", "preview", "feat/y", "2026-01-01T00:00:00Z")
    code, out = run(config, "teardown", "demo", "feat/x")
    assert code == 0
    assert "removed 1 preview(s) for branch feat/x" in out
    assert not (config.base_dir / "demo" / "aaaaaaaa").exists()
    assert (config.base_dir / "demo" / "bbbbbbbb").exists()
    [status] = host_statuses(config)
    assert status["state"] == "success"
    assert status["message"] == "teardown of feat/x done"
    assert "removed 1 preview" in config.state.log_path(status["id"]).read_text()
    assert "feat/x" not in (config.state_dir / "index" / "index.json").read_text()


def test_rm_slot(config: Config) -> None:
    deployed(config, "demo", "next", "next", "main", "2026-01-01T00:00:00Z")
    assert run(config, "rm", "demo", "next")[0] == 0
    assert not (config.base_dir / "demo" / "next").exists()


@pytest.mark.parametrize("slot", ["prod", "..", "nope"])
def test_rm_refuses(config: Config, slot: str) -> None:
    deployed(config, "demo", "prod", "prod", "main", "2026-01-01T00:00:00Z")
    assert run(config, "rm", "demo", slot)[0] == 1
    assert (config.base_dir / "demo" / "prod").exists()
    assert host_statuses(config) == []


def test_prune_no_record(config: Config) -> None:
    assert run(config, "prune", "--no-record")[0] == 0
    assert host_statuses(config) == []


def test_prune_applies_keep_limits_but_keeps_current(config: Config) -> None:
    # keep_releases = 2 in the fixture; the current release is the oldest
    deployed(config, "demo", "prod", "prod", "main", "2026-01-01T00:00:00Z")
    releases = config.base_dir / "demo" / "prod" / "releases"
    os.utime(releases / "x", (0, 0))
    for i, name in enumerate(["a", "b", "c"], start=1):
        (releases / name).mkdir()
        os.utime(releases / name, (i * 100, i * 100))
    assert run(config, "prune", "demo")[0] == 0
    assert sorted(p.name for p in releases.iterdir()) == ["b", "c", "x"]
    [status] = host_statuses(config)
    assert status["message"] == "prune demo done"


def test_jobs_and_log(config: Config) -> None:
    config.state.write_status("old-job-0001", "success", "deployed a")
    deployed(config, "demo", "aaaaaaaa", "preview", "feat/x", "2026-01-01T00:00:00Z")
    run(config, "teardown", "demo", "feat/x")
    [status] = host_statuses(config)
    _, out = run(config, "jobs", "-n", "5")
    assert sorted(line.split()[2] for line in out.splitlines()) == sorted([status["id"], "old-job-0001"])
    _, out = run(config, "jobs", "-n", "1")
    assert len(out.splitlines()) == 1
    _, out = run(config, "jobs", "demo")
    [line] = out.splitlines()
    assert line.split()[1:7] == ["success", status["id"], "demo", "teardown", "preview", "feat/x"]
    _, out = run(config, "jobs", "prodonly")
    assert out == ""
    _, log = run(config, "log", status["id"])
    assert "teardown of feat/x (host)" in log
    assert run(config, "log", "../../etc/passwd")[0] == 1


def test_index_rebuilds_listing(config: Config) -> None:
    deployed(config, "demo", "next", "next", "main", "2026-01-01T00:00:00Z")
    assert run(config, "index")[0] == 0
    assert "next-demo" in (config.state_dir / "index" / "index.json").read_text()


def test_inventory_prints_json_per_site(config: Config) -> None:
    code, out = run(config, "inventory", "demo")
    assert code == 0
    assert list(json.loads(out)) == ["demo"]


def test_inventory_fails_when_a_site_fails(config: Config) -> None:
    code, out = run(config, "inventory", "--refresh")
    assert code == 1
    data = json.loads(out)
    assert set(data) == {"demo", "prodonly", "blog"}
    assert "error" in data["blog"]


def test_inventory_quiet(config: Config) -> None:
    code, out = run(config, "inventory", "demo", "--refresh", "--quiet")
    assert (code, out) == (0, "")
    assert (config.state_dir / "inventory" / "demo.json").exists()


def test_backups_reads_the_cache(tmp_path: Path) -> None:
    cfg = make_config(tmp_path, dests=("nas",))
    (tmp_path / "state" / "backups").mkdir(parents=True)
    (tmp_path / "state" / "backups" / "shop.json").write_text(json.dumps({"site": "shop", "stale": False}))
    code, out = run(cfg, "backups")
    assert code == 0
    assert json.loads(out)["sites"]["shop"] == {"site": "shop", "stale": False}


def test_backups_exits_1_when_stale_or_missing(tmp_path: Path) -> None:
    cfg = make_config(tmp_path, dests=("nas",))
    assert run(cfg, "backups", "shop")[0] == 1  # no cache yet
    (tmp_path / "state" / "backups").mkdir(parents=True)
    (tmp_path / "state" / "backups" / "shop.json").write_text(json.dumps({"stale": True}))
    assert run(cfg, "backups", "shop")[0] == 1


def test_backups_exits_1_when_the_last_run_failed_even_if_not_stale(tmp_path: Path) -> None:
    cfg = make_config(tmp_path, dests=("nas",))
    (tmp_path / "state" / "backups").mkdir(parents=True)
    cache = tmp_path / "state" / "backups" / "shop.json"
    cache.write_text(json.dumps({"stale": False, "last_run": {"ok": True}}))
    assert run(cfg, "backups", "shop")[0] == 0
    cache.write_text(json.dumps({"stale": False, "last_run": None}))
    assert run(cfg, "backups", "shop")[0] == 0  # no run recorded: nothing failed
    cache.write_text(json.dumps({"stale": False, "last_run": {"ok": False, "error": "boom"}}))
    code, out = run(cfg, "backups", "shop")
    assert code == 1 and json.loads(out)["sites"]["shop"]["last_run"]["error"] == "boom"


def test_backups_refuses_a_site_without_backup(tmp_path: Path) -> None:
    assert run(make_config(tmp_path), "backups", "nope")[0] == 1
