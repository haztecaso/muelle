import io
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from muelle import preview, previewd
from muelle.preview import Layout
from muelle.preview_config import PreviewConfig
from muelle.previewd import Previewd
from muelle.sites import ActionError

ARCHIVE = "wordpress_blog_20261211T043730Z"
T0 = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)


class FakeHost:
    def __init__(self) -> None:
        self.calls: list[tuple[str, ...]] = []
        self.start_rc = 0
        self.mounts: set[Path] = set()
        self.active: set[str] = set()
        self.unmounted: list[Path] = []
        self.serving = True

    def systemctl(self, *args: str, timeout: float = 60) -> subprocess.CompletedProcess[str]:
        self.calls.append(args)
        return subprocess.CompletedProcess(
            args, self.start_rc if args[0] == "start" else 0, "", "boom" if self.start_rc else ""
        )

    def prepare(self, layout: Layout, user: str, group: str) -> None:
        for p in (layout.mnt, layout.merged, layout.upper, layout.work, layout.db, layout.run / "t"):
            p.mkdir(parents=True, exist_ok=True)

    def mounted(self, path: Path) -> bool:
        return path in self.mounts

    def umount(self, path: Path) -> None:
        self.unmounted.append(path)
        self.mounts.discard(path)

    def diagnose(self, layout: Layout) -> str:
        return f"{layout.units[-1]} failed:\nwhy"

    def wait_serving(self, layout: Layout, timeout: float) -> bool:
        return self.serving

    def active_labels(self) -> set[str]:
        return self.active


class Clock:
    now = T0

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def cfg(tmp_path: Path) -> PreviewConfig:
    return PreviewConfig(
        executor="local", scratch_dir=tmp_path / "scratch", run_dir=tmp_path / "run", socket=tmp_path / "p.sock",
        user="muelle-preview", web_group="nginx", default_ttl=3600, max_ttl=86400, max_previews=2,
        mariadb=Path("/m"), php=Path("/p"), php_ini=Path("/p.ini"), nginx=Path("/n"),
    )  # fmt: skip


@pytest.fixture
def host() -> FakeHost:
    return FakeHost()


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def daemon(cfg: PreviewConfig, host: FakeHost, clock: Clock) -> Previewd:
    return Previewd(cfg, {"nas"}, host, clock)


def raw(site: str = "blog", stamp: str = "20261211T043730Z", **over: Any) -> dict[str, Any]:
    label = preview.label_for(site, f"wordpress_{site}_{stamp}")
    return {
        "site": site, "archive": f"wordpress_{site}_{stamp}", "destination": "nas", "root": f"/var/www/{site}",
        "dump_dir": f"/var/lib/muelle-backup-dumps/{site}", "public_host": f"{label}.muelle.test",
        "origin_host": f"{site}.test", "ttl": 3600,
    } | over  # fmt: skip


def test_up_starts_the_target_and_records_it(daemon: Previewd, host: FakeHost, cfg: PreviewConfig) -> None:
    result = daemon.up(raw())
    label = "blog-deba29"
    assert host.calls == [("start", f"muelle-preview@{label}.target")]
    assert (result["state"], result["remaining"], result["existing"]) == ("ready", 3600, False)
    layout = Layout(cfg, label)
    params = json.loads(layout.params.read_text())
    assert params["root"] == "/var/www/blog" and params["label"] == label
    assert json.loads(layout.status.read_text())["archive"] == ARCHIVE
    assert preview.read_record(layout.record) is not None


def test_up_is_idempotent(daemon: Previewd, host: FakeHost) -> None:
    daemon.up(raw())
    again = daemon.up(raw())
    assert again["existing"] is True
    assert [c for c in host.calls if c[0] == "start"] == [("start", "muelle-preview@blog-deba29.target")]


def test_two_archives_with_the_same_label_do_not_share_a_preview(
    daemon: Previewd, monkeypatch: pytest.MonkeyPatch
) -> None:
    daemon.up(raw())
    monkeypatch.setattr(preview, "label_for", lambda site, archive: "blog-deba29")
    with pytest.raises(ActionError, match="is of another archive: stop it first"):
        daemon.up(raw(stamp="20261211T050000Z"))
    assert daemon.up(raw())["existing"] is True


def test_a_failed_start_cleans_up_and_names_the_unit_that_failed(
    daemon: Previewd, host: FakeHost, cfg: PreviewConfig
) -> None:
    host.start_rc = 1
    with pytest.raises(ActionError, match=r"did not start: muelle-preview-store@blog-[0-9a-f]{6}.service failed:\nwhy"):
        daemon.up(raw())
    layout = Layout(cfg, "blog-deba29")
    assert not layout.scratch.exists() and not layout.run.exists() and not layout.record.exists()
    assert ("stop", *layout.units, layout.target) in host.calls


def test_a_web_server_that_never_listens_fails_the_start(daemon: Previewd, host: FakeHost, cfg: PreviewConfig) -> None:
    host.serving = False
    with pytest.raises(ActionError, match="did not listen"):
        daemon.up(raw())
    assert not Layout(cfg, "blog-deba29").record.exists()


def test_previews_are_limited(daemon: Previewd) -> None:
    daemon.up(raw())
    daemon.up(raw("shop"))
    with pytest.raises(ActionError, match="2 previews are running"):
        daemon.up(raw("news"))


def test_up_refuses_bad_params_before_touching_anything(daemon: Previewd, host: FakeHost) -> None:
    with pytest.raises(ActionError):
        daemon.up(raw(root="/var/www/../etc"))
    assert host.calls == []


def test_down_waits_for_the_units_before_removing_anything(
    daemon: Previewd, host: FakeHost, cfg: PreviewConfig
) -> None:
    daemon.up(raw())
    layout = Layout(cfg, "blog-deba29")
    daemon.down(layout.label)
    stop = [c for c in host.calls if c[0] == "stop"]
    # one call naming every service and the target: systemctl then waits for all of them
    assert stop[-1] == ("stop", *layout.units, layout.target)
    # and a failed start leaves no failed unit behind
    assert ("reset-failed", *layout.units, layout.target) in host.calls
    assert [u.split("@")[0] for u in layout.units] == [
        f"muelle-preview-{n}" for n in ("web", "php", "import", "overlay", "db", "store")
    ]


def test_down_removes_what_up_created(daemon: Previewd, host: FakeHost, cfg: PreviewConfig) -> None:
    daemon.up(raw())
    layout = Layout(cfg, "blog-deba29")
    (layout.upper / "wp-config.php").write_text("x")
    assert daemon.down(layout.label) == {"label": layout.label, "stopped": True}
    assert not layout.scratch.exists() and not layout.run.exists() and not layout.record.exists()
    assert daemon.listing() == {"previews": []}


def test_down_of_a_label_with_nothing_to_remove_says_it_stopped_nothing(daemon: Previewd) -> None:
    assert daemon.down("blog-deba29") == {"label": "blog-deba29", "stopped": False}


def test_down_never_deletes_through_a_mount(daemon: Previewd, host: FakeHost, cfg: PreviewConfig) -> None:
    daemon.up(raw())
    layout = Layout(cfg, "blog-deba29")
    (layout.mnt / "precious").write_text("archive")
    host.mounts = {layout.mnt}
    with pytest.raises(ActionError, match="still in use"):
        daemon.down(layout.label)
    assert host.unmounted == [layout.mnt]
    assert (layout.mnt / "precious").exists()


@pytest.mark.parametrize("label", ["../etc", "blog-xyz", "blog", "BLOG-deba29", "blog-deba2", "blog-deba29-", 5, None])
def test_down_validates_the_label(daemon: Previewd, label: object) -> None:
    with pytest.raises(ActionError, match="invalid preview label"):
        daemon.down(label)


def test_extend_moves_expiry_from_now_and_is_capped(daemon: Previewd, clock: Clock, cfg: PreviewConfig) -> None:
    daemon.up(raw())
    label = "blog-deba29"
    clock.now = datetime(2026, 12, 11, 12, 30, tzinfo=UTC)
    view = daemon.extend(label, 3600)
    assert (view["expires"], view["remaining"]) == ("2026-12-11T13:30:00Z", 3600)
    assert json.loads(Layout(cfg, label).status.read_text())["expires"] == "2026-12-11T13:30:00Z"
    with pytest.raises(ActionError, match="seconds must be between"):
        daemon.extend(label, 10**9)
    with pytest.raises(ActionError, match="no running preview"):
        daemon.extend("gone-a90530", 600)


def test_list_computes_remaining_when_read(daemon: Previewd, clock: Clock) -> None:
    daemon.up(raw())
    clock.now = datetime(2026, 12, 11, 12, 20, tzinfo=UTC)
    (entry,) = daemon.listing()["previews"]
    assert (entry["remaining"], entry["expired"]) == (2400, False)


def test_sweep_stops_expired_previews_and_orphans(
    daemon: Previewd, host: FakeHost, clock: Clock, cfg: PreviewConfig
) -> None:
    daemon.up(raw())
    daemon.up(raw("shop", ttl=7200))
    orphan = Layout(cfg, "gone-a90530")
    orphan.scratch.mkdir(parents=True)
    orphan.run.mkdir(parents=True)
    host.active = {"ghost-20bc73"}
    clock.now = datetime(2026, 12, 11, 13, 30, tzinfo=UTC)
    assert daemon.sweep()["removed"] == [
        "blog-deba29",
        "ghost-20bc73",
        "gone-a90530",
    ]
    assert [e["label"] for e in daemon.listing()["previews"]] == ["shop-0130f6"]
    assert not orphan.scratch.exists()


def serve(daemon: Previewd, request: bytes) -> tuple[int, dict[str, Any]]:
    out = io.BytesIO()
    code = previewd.serve(daemon, io.BytesIO(request), out)
    return code, json.loads(out.getvalue())


def test_serve_protocol(daemon: Previewd) -> None:
    assert serve(daemon, b'{"action": "list"}\n') == (0, {"ok": True, "result": {"previews": []}})
    for request, error in [
        (b"nope\n", "invalid JSON"),
        (b"[]\n", "request must be an object"),
        (b'{"action": "reboot"}\n', "unknown action 'reboot'"),
        (b'{"action": "list", "x": 1}\n', "request must be an object"),
        (b'{"action": "up", "params": []}\n', "params must be an object"),
        (b'{"action": "up", "params": {"site": "blog"}}\n', "params must be exactly"),
    ]:
        code, response = serve(daemon, request)
        # the refusal reaches the client; the helper's own unit does not end up failed
        assert code == 0 and not response["ok"] and error in response["error"], (request, response)
