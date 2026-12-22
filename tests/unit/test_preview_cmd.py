import dataclasses
import io
import json
import socketserver
import tempfile
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from helpers import make_config

from muelle import cli, preview_cmd, previewd
from muelle.agent import Agent
from muelle.config import Config
from muelle.executor import LocalExecutor
from muelle.jobs import JobStore
from muelle.preview_actions import make
from muelle.preview_config import PreviewConfig
from muelle.sites import ActionError


@pytest.fixture
def socket_path() -> Iterator[Path]:
    # AF_UNIX paths hold about 108 bytes: tmp_path can exceed that with a long TMPDIR or a long test id
    with tempfile.TemporaryDirectory(prefix="muelle-", dir="/tmp") as folder:
        yield Path(folder) / "helper.sock"


@pytest.fixture
def config(tmp_path: Path, socket_path: Path) -> Config:
    cfg = make_config(tmp_path)
    shop = dataclasses.replace(cfg.sites["shop"], domain="shop.test")
    previews = PreviewConfig(
        executor="local", scratch_dir=tmp_path / "s", run_dir=tmp_path / "r", socket=socket_path,
        user="u", web_group="g", default_ttl=3600, max_ttl=86400, max_previews=3,
        mariadb=Path("/m"), php=Path("/p"), php_ini=Path("/p.ini"), nginx=Path("/n"),
    )  # fmt: skip
    return dataclasses.replace(cfg, sites={"shop": shop}, previews=previews)


class FakeHelper(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    """Answers the helper protocol with canned results and keeps what it was asked."""

    daemon_threads = True

    def __init__(self, path: Path) -> None:
        self.requests: list[dict[str, Any]] = []
        outer = self

        class Handler(socketserver.StreamRequestHandler):
            def handle(self) -> None:
                req = json.loads(self.rfile.readline())
                outer.requests.append(req)
                if req["action"] == "down" and req["params"]["label"] == "missing-6cb3b5":
                    out: dict[str, Any] = {"ok": False, "error": "no such preview"}
                else:
                    out = {"ok": True, "result": {"echo": req, "public_host": "h.m.test"}}
                self.wfile.write(json.dumps(out).encode() + b"\n")

        super().__init__(str(path), Handler)


@pytest.fixture
def local(config: Config, tmp_path: Path, socket_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeHelper]:
    helper = FakeHelper(socket_path)
    threading.Thread(target=helper.serve_forever, daemon=True).start()
    (tmp_path / "jobs").mkdir()
    assert config.previews
    agent = Agent(JobStore(tmp_path / "jobs"), make(config.previews), workers=0)
    monkeypatch.setattr(preview_cmd, "make_executor", lambda cfg, name: LocalExecutor(agent))
    yield helper
    helper.shutdown()
    helper.server_close()


def test_start_sends_what_the_site_says_and_nothing_else(config: Config, local: FakeHelper, tmp_path: Path) -> None:
    out = io.StringIO()
    preview_cmd.start(config, "shop", "wordpress_shop_20261211T043730Z", "cloud", "2h", out)
    (req,) = local.requests
    assert req["action"] == "up"
    assert req["params"] == {
        "site": "shop", "archive": "wordpress_shop_20261211T043730Z", "destination": "cloud",
        "root": "/srv/w/shop.test", "dump_dir": str(tmp_path / "dumps"),
        "public_host": "shop-0130f6.m.test", "origin_host": "shop.test", "ttl": 7200,
    }  # fmt: skip
    assert json.loads(out.getvalue())["url"] == "https://h.m.test/"


def test_start_defaults(config: Config, local: FakeHelper, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        preview_cmd.backup_inventory,
        "read_view",
        lambda cfg, name: {"destinations": {"cloud": {"last": "wordpress_shop_20261201T000000Z"}}},
    )
    preview_cmd.start(config, "shop", None, "cloud", None, io.StringIO())
    params = local.requests[0]["params"]
    assert (params["archive"], params["ttl"]) == ("wordpress_shop_20261201T000000Z", 3600)
    with pytest.raises(preview_cmd.PreviewCmdError, match="no archive of shop known in nas"):
        preview_cmd.start(config, "shop", None, "nas", None, io.StringIO())


@pytest.mark.parametrize(
    ("site", "archive", "message"),
    [
        ("nope", None, "no WordPress backup"),
        ("shop", "static_shop_20261211T043730Z", "not a wordpress archive"),
        ("shop", "wordpress_other_20261211T043730Z", "not a wordpress archive"),
    ],
)
def test_start_refuses(config: Config, local: FakeHelper, site: str, archive: str | None, message: str) -> None:
    with pytest.raises(preview_cmd.PreviewCmdError, match=message):
        preview_cmd.start(config, site, archive, "nas", None, io.StringIO())
    assert local.requests == []


def test_start_needs_previews(config: Config) -> None:
    with pytest.raises(preview_cmd.PreviewCmdError, match="not enabled"):
        preview_cmd.start(dataclasses.replace(config, previews=None), "shop", None, None, None, io.StringIO())


def test_stop_extend_list_and_helper_errors(config: Config, local: FakeHelper) -> None:
    preview_cmd.stop(config, "shop-0130f6", io.StringIO())
    preview_cmd.extend(config, "shop-0130f6", "30m", io.StringIO())
    preview_cmd.listing(config, io.StringIO())
    assert [(r["action"], r["params"]) for r in local.requests] == [
        ("down", {"label": "shop-0130f6"}),
        ("extend", {"label": "shop-0130f6", "seconds": 1800}),
        ("list", {}),
    ]
    with pytest.raises(preview_cmd.PreviewCmdError, match="no such preview"):
        preview_cmd.stop(config, "missing-6cb3b5", io.StringIO())


@pytest.mark.parametrize(("text", "seconds"), [("90", 90), ("90s", 90), ("15m", 900), ("2h", 7200), ("1d", 86400)])
def test_parse_ttl(text: str, seconds: int) -> None:
    assert preview_cmd.parse_ttl(text) == seconds


@pytest.mark.parametrize("text", ["", "h", "1w", "-5m", "1.5h"])
def test_parse_ttl_refuses(text: str) -> None:
    with pytest.raises(preview_cmd.PreviewCmdError):
        preview_cmd.parse_ttl(text)


def test_cli_reports_errors(config: Config, capsys: pytest.CaptureFixture[str]) -> None:
    assert (
        cli.run(
            ["preview", "start", "shop", "wordpress_shop_20261211T043730Z"], dataclasses.replace(config, previews=None)
        )
        == 1
    )
    assert "previews are not enabled" in capsys.readouterr().err


def test_the_helper_client_surfaces_refusals(tmp_path: Path) -> None:
    with pytest.raises(ActionError, match="cannot reach the preview helper"):
        previewd.request(tmp_path / "none.sock", "list")
