import json
from typing import Any, Literal

import pytest
from helpers import NOW, SHA, deploy, with_deploy

from muelle import protocol, receive
from muelle.config import Config
from muelle.receive import Rejected, field, validate


def rejected(payload: object, config: Config, site: str = "demo") -> str:
    with pytest.raises(Rejected) as e:
        validate(payload, site, config, NOW)
    return str(e.value)


def test_field_reads_like_jq_tostring() -> None:
    assert field({"a": "x"}, "a") == "x"
    assert field({"a": 12}, "a") == "12"
    assert field({"a": None}, "a") == ""
    assert field({"a": False}, "a") == ""
    assert field({}, "a") == ""


def test_valid_deploy(config: Config) -> None:
    assert validate(deploy(), "demo", config, NOW) == "https://next-demo.muelle.test"


def test_prod_deploy_reports_prod_url(config: Config) -> None:
    assert validate(deploy(env="prod"), "demo", config, NOW) == "https://demo.test"


def test_preview_url_uses_slot(config: Config) -> None:
    url = validate(deploy(env="preview", branch="feat/x"), "demo", config, NOW)
    slot = protocol.slot_for("demo", "preview", "feat/x", SHA)
    assert url == f"https://{slot}-demo.muelle.test"


def test_public_apex_moves_next_and_previews(config: Config) -> None:
    config = with_deploy(config, "demo", public_apex="demo.test")
    slot = protocol.slot_for("demo", "preview", "feat/x", SHA)
    assert validate(deploy(env="preview", branch="feat/x"), "demo", config, NOW) == f"https://{slot}.demo.test"
    assert validate(deploy(), "demo", config, NOW) == "https://next.demo.test"
    assert validate(deploy(env="prod"), "demo", config, NOW) == "https://demo.test"


def test_missing_protocol_means_1(config: Config) -> None:
    payload = deploy()
    del payload["protocol"]
    validate(payload, "demo", config, NOW)


def test_valid_teardown(config: Config) -> None:
    payload = protocol.teardown_payload(id="test-0002", site="demo", branch="feat/x", ts=NOW)
    assert validate(payload, "demo", config, NOW) == ""


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"protocol": 2}, "unsupported protocol '2'"),
        ({"id": "short"}, "invalid id"),
        ({"id": "has space ok"}, "invalid id"),
        ({"site": "prodonly"}, "site does not match hook"),
        ({"ts": "soon"}, "invalid ts"),
        ({"ts": NOW - 301}, "stale or future request"),
        ({"ts": NOW + 301}, "stale or future request"),
        ({"branch": ""}, "invalid branch"),
        ({"branch": "a..b"}, "invalid branch"),
        ({"branch": "x y"}, "invalid branch"),
        ({"branch": "main\n"}, "invalid branch"),
        ({"env": "staging"}, "invalid env"),
        ({"sha": "abc"}, "invalid sha"),
        ({"sha256": "0" * 63}, "invalid sha256"),
        ({"artifact_url": "https://api.github.com/repos/owner/other/x"}, "artifact_url not allowed"),
        ({"artifact_url": "https://api.github.com/repos/owner/demo/a b"}, "invalid artifact_url"),
        ({"artifact_url": "https://api.github.com/repos/owner/demo/../other/x"}, "invalid artifact_url"),
        ({"artifact_url": "https://api.github.com/repos/owner/demo/%2e%2e/other/x"}, "invalid artifact_url"),
        ({"artifact_url": "https://api.github.com/repos/owner/demo/a/%2E%2e/x"}, "invalid artifact_url"),
        ({"action": "explode"}, "invalid action"),
        ({"action": "teardown", "env": "next"}, "teardown only applies to previews"),
    ],
)
def test_rejections(config: Config, overrides: dict[str, Any], message: str) -> None:
    assert message in rejected(deploy(**overrides), config)


def test_env_not_allowed_for_site(config: Config) -> None:
    payload = deploy(
        site="prodonly",
        env="preview",
        artifact_url="https://api.github.com/repos/owner/prodonly/x",
    )
    assert rejected(payload, config, site="prodonly") == "env 'preview' not allowed for site 'prodonly'"


def with_prod_branches(config: Config, branches: tuple[str, ...] | None) -> Config:
    return with_deploy(config, "demo", prod_branches=branches)


def test_prod_defaults_to_main(config: Config) -> None:
    assert rejected(deploy(env="prod", branch="feat/x"), config) == (
        "branch 'feat/x' may not deploy to prod (allowed: main)"
    )
    # other envs are not restricted
    validate(deploy(env="next", branch="feat/x"), "demo", config, NOW)


def test_prod_branches(config: Config) -> None:
    config = with_prod_branches(config, ("main", "release"))
    validate(deploy(env="prod", branch="release"), "demo", config, NOW)
    assert "may not deploy to prod" in rejected(deploy(env="prod", branch="releases"), config)


def test_prod_branches_null_allows_any(config: Config) -> None:
    validate(deploy(env="prod", branch="feat/x"), "demo", with_prod_branches(config, None), NOW)


def test_unknown_site(config: Config) -> None:
    assert rejected(deploy(site="ghost"), config, site="ghost") == "unknown site"


def test_site_not_deployed_from_ci_is_unknown(config: Config) -> None:
    assert rejected(deploy(site="blog"), config, site="blog") == "unknown site"


def test_not_an_object(config: Config) -> None:
    assert rejected([1, 2], config) == "payload is not a JSON object"


def test_handle_saves_pending_and_starts_worker(config: Config) -> None:
    spawned: list[str] = []
    raw = json.dumps(deploy())
    response = receive.handle(raw, "demo", config, NOW, spawn=lambda _c, id: spawned.append(id))
    assert response == {
        "id": "test-0001",
        "state": "queued",
        "url": "https://next-demo.muelle.test",
        "status_url": "https://muelle.test/status/test-0001",
    }
    assert spawned == ["test-0001"]
    pending = config.state_dir / "pending" / "test-0001.json"
    assert pending.read_text() == raw
    assert pending.stat().st_mode & 0o777 == 0o600
    status = json.loads((config.state_dir / "status" / "test-0001.json").read_text())
    assert status["state"] == "queued"
    assert "branch" not in status  # /status/ is public
    job = config.state.read_job("test-0001")
    assert {k: job[k] for k in ("site", "action", "env", "branch", "sha")} == {
        "site": "demo",
        "action": "deploy",
        "env": "next",
        "branch": "main",
        "sha": SHA,
    }


def test_handle_rejects_replayed_id(config: Config) -> None:
    raw = json.dumps(deploy())
    receive.handle(raw, "demo", config, NOW, spawn=lambda _c, _id: None)
    with pytest.raises(Rejected, match="id already used"):
        receive.handle(raw, "demo", config, NOW, spawn=lambda _c, _id: None)
    # also after the worker consumed the pending file
    (config.state_dir / "pending" / "test-0001.json").unlink()
    with pytest.raises(Rejected, match="id already used"):
        receive.handle(raw, "demo", config, NOW, spawn=lambda _c, _id: None)


def test_handle_rejects_invalid_json(config: Config) -> None:
    with pytest.raises(Rejected, match="not a JSON object"):
        receive.handle("{", "demo", config, NOW)


def test_main_reports_errors_on_stderr(
    config: Config, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path
) -> None:
    config_file = tmp_path / "config.json"
    config_file.write_text(
        json.dumps(
            {
                "domain": config.domain,
                "base_dir": str(config.base_dir),
                "state_dir": str(config.state_dir),
                "max_skew": 300,
                "keep_releases": 2,
                "keep_previews": 2,
                "max_artifact_bytes": 1,
                "max_extracted_bytes": 1,
                "max_artifact_files": 1,
                "sites": {},
            }
        )
    )
    monkeypatch.setenv("MUELLE_CONFIG", str(config_file))
    monkeypatch.setenv("MUELLE_PAYLOAD", json.dumps(deploy()))
    assert receive.main(["demo"]) == 1
    assert "muelle: unknown site" in capsys.readouterr().err


RUN = "https://github.com/owner/demo/actions/runs/7"


def notice(action: Literal["announce", "abort"] = "announce", **overrides: Any) -> dict[str, Any]:
    payload = protocol.notice_payload(
        id="test-0100", site="demo", action=action, env="next", branch="main", sha=SHA, run_url=RUN, ts=NOW
    )
    payload.update(overrides)
    return payload


def test_run_url_is_optional_and_checked(config: Config) -> None:
    validate(deploy(run_url=RUN), "demo", config, NOW)
    validate(deploy(run_url=""), "demo", config, NOW)
    for bad in [
        "https://github.com/other/demo/actions/runs/7",
        "https://github.com/owner/demo/actions/runs/7/attempts/2",
        "https://github.com/owner/demo/actions/runs/x",
        "http://github.com/owner/demo/actions/runs/7",
        "https://github.com.evil/owner/demo/actions/runs/7",
    ]:
        assert rejected(deploy(run_url=bad), config) == "invalid run_url"


def test_valid_notices(config: Config) -> None:
    assert validate(notice(), "demo", config, NOW) == "https://next-demo.muelle.test"
    assert validate(notice("abort"), "demo", config, NOW) == "https://next-demo.muelle.test"
    assert validate(notice(run_url=""), "demo", config, NOW) == "https://next-demo.muelle.test"


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"sha": ""}, "invalid sha"),
        ({"env": "staging"}, "invalid env"),
        ({"env": "prod", "branch": "feat/x"}, "may not deploy to prod"),
    ],
)
def test_notice_rejections(config: Config, overrides: dict[str, Any], message: str) -> None:
    assert message in rejected(notice(**overrides), config)


def no_spawn(_config: Config, _id: str) -> None:
    raise AssertionError("notices do not start a worker")


def listed(config: Config) -> list[tuple[str, str, str]]:
    data = json.loads((config.state_dir / "index" / "index.json").read_text())
    return [(j["action"], j["state"], j["message"]) for j in data["jobs"]]


def test_handle_announce_lists_the_build(config: Config) -> None:
    response = receive.handle(json.dumps(notice()), "demo", config, NOW, spawn=no_spawn)
    assert response == {"id": "test-0100", "state": "queued", "url": "https://next-demo.muelle.test"}
    assert not (config.state_dir / "pending" / "test-0100.json").exists()
    assert config.state.read_job("test-0100")["run_url"] == RUN
    assert listed(config) == [("announce", "queued", "building in CI")]
    with pytest.raises(Rejected, match="id already used"):
        receive.handle(json.dumps(notice()), "demo", config, NOW, spawn=no_spawn)


def test_a_notice_cannot_take_an_id_that_another_request_already_claimed(config: Config) -> None:
    # the other request has created its job file and not yet written its status
    config.state.job_path("test-0100").touch()
    assert not config.state.status_path("test-0100").exists()
    with pytest.raises(Rejected, match="id already used"):
        receive.handle(json.dumps(notice()), "demo", config, NOW, spawn=no_spawn)
    assert not config.state.status_path("test-0100").exists()


def test_handle_abort_fails_the_announce_of_the_same_run(config: Config) -> None:
    receive.handle(json.dumps(notice()), "demo", config, NOW, spawn=no_spawn)
    other = notice("abort", id="test-0101", run_url="https://github.com/owner/demo/actions/runs/8")
    assert receive.handle(json.dumps(other), "demo", config, NOW, spawn=no_spawn)["state"] == "ignored"
    assert not config.state.status_path("test-0101").exists()
    response = receive.handle(json.dumps(notice("abort", id="test-0102")), "demo", config, NOW, spawn=no_spawn)
    assert response["state"] == "failure"
    assert listed(config) == [("abort", "failure", "failed: build failed or was cancelled in CI")]


def test_handle_abort_leaves_a_deploy_alone(config: Config) -> None:
    receive.handle(json.dumps(notice()), "demo", config, NOW, spawn=no_spawn)
    receive.handle(json.dumps(deploy(id="test-0103", run_url=RUN)), "demo", config, NOW, spawn=lambda _c, _id: None)
    response = receive.handle(json.dumps(notice("abort", id="test-0104")), "demo", config, NOW, spawn=no_spawn)
    assert response["state"] == "ignored"
