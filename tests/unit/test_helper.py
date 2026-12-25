import dataclasses
import io
import json
import signal
import socket
import threading
import time
from typing import Any

import pytest

from muelle import helper
from muelle.config import Config, SiteHelperConfig
from muelle.sites import ActionError


@pytest.fixture(autouse=True)
def actions(monkeypatch: pytest.MonkeyPatch) -> None:
    def echo(site: Any, params: dict[str, Any]) -> dict[str, Any]:
        if "bad" in params:
            raise ActionError("bad parameter")
        if "boom" in params:
            raise RuntimeError("boom")
        return {"site": site.name, "params": params}

    monkeypatch.setitem(helper.ACTIONS, "wordpress", {"echo": echo})


def serve(config: Config, request: bytes, site: str = "blog", user: str = "wpblog") -> tuple[int, dict[str, Any]]:
    out = io.BytesIO()
    code = helper.serve(config, site, io.BytesIO(request), out, user=user)
    return code, json.loads(out.getvalue())


def test_runs_a_whitelisted_action(config: Config) -> None:
    code, resp = serve(config, b'{"action": "echo", "params": {"a": 1}}\n')
    assert (code, resp) == (0, {"ok": True, "result": {"site": "blog", "params": {"a": 1}}})


def test_the_dump_has_its_own_budget(config: Config) -> None:
    limited = dataclasses.replace(config, site_helper=SiteHelperConfig(timeout_sec=5, dump_timeout_sec=50))
    assert helper.budget("dump", limited) == 50
    assert [helper.budget(a, limited) for a in ("inventory", "maintenance", "cleanup")] == [5, 5, 5]
    assert helper.budget("inventory", config) == 120 and helper.budget("dump", config) == 3600  # the defaults


def test_an_action_past_its_budget_is_stopped_and_cleans_up(config: Config, monkeypatch: pytest.MonkeyPatch) -> None:
    ran: list[str] = []

    def slow(site: Any, params: dict[str, Any]) -> dict[str, Any]:
        try:
            time.sleep(10)
        finally:
            ran.append("finally")
        return {}

    monkeypatch.setitem(helper.ACTIONS, "wordpress", {"slow": slow})
    monkeypatch.setattr(helper, "budget", lambda action, config: 1)
    started = time.monotonic()
    code, resp = serve(config, b'{"action": "slow"}\n')
    assert time.monotonic() - started < 5
    assert (code, resp) == (1, {"ok": False, "error": "timed out after 1 s"}) and ran == ["finally"]
    assert signal.getitimer(signal.ITIMER_REAL)[0] == 0  # no alarm left armed


def test_params_are_optional(config: Config) -> None:
    assert serve(config, b'{"action": "echo"}\n')[1]["result"]["params"] == {}


@pytest.mark.parametrize(
    ("request_", "error"),
    [
        (b"not json\n", "invalid JSON"),
        (b"[1]\n", "request must be an object"),
        (b'{"action": "echo", "x": 1}\n', "unknown keys ['x']"),
        (b'{"action": "rm"}\n', "unknown action 'rm'"),
        (b'{"action": "echo", "params": []}\n', "params must be an object"),
        (b'{"action": "echo", "params": {"bad": 1}}\n', "bad parameter"),
        (b'{"action": "echo", "params": {"boom": 1}}\n', "internal error"),
        (b"{" + b" " * helper.MAX_REQUEST + b"}\n", "request too large"),
    ],
)
def test_rejects(config: Config, request_: bytes, error: str) -> None:
    code, resp = serve(config, request_)
    assert (code, resp) == (1, {"ok": False, "error": error})


def test_refuses_sites_without_helper(config: Config) -> None:
    assert serve(config, b'{"action": "echo"}\n', site="demo", user="muelle")[1]["error"] == "no helper for site 'demo'"


def test_refuses_the_wrong_user(config: Config) -> None:
    assert serve(config, b'{"action": "echo"}\n', user="muelle")[1]["error"] == "running as muelle, not wpblog"


def test_request_over_the_socket(config: Config) -> None:
    site = config.sites["blog"]
    assert site.helper is not None
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as server:
        server.bind(str(site.helper.socket))
        server.listen(1)

        def accept() -> None:
            conn, _ = server.accept()
            with conn, conn.makefile("rb") as inp, conn.makefile("wb") as out:
                helper.serve(config, "blog", inp, out, user="wpblog")

        t = threading.Thread(target=accept)
        t.start()
        assert helper.request(site, "echo", {"a": 1}) == {"site": "blog", "params": {"a": 1}}
        t.join()


def test_request_reports_errors(config: Config) -> None:
    site = config.sites["blog"]
    with pytest.raises(helper.HelperError, match="cannot reach the helper of blog"):
        helper.request(site, "echo")
    with pytest.raises(helper.HelperError, match="demo has no helper"):
        helper.request(config.sites["demo"], "echo")
