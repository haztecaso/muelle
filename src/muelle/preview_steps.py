"""`muelle-preview-step <step> <label>`: what each unit of a preview runs.

The units are static templates (nix/modules/core/previews.nix); everything
they need is in `<runDir>/<label>/params.json`, which the root helper wrote
after validating it. Steps that end in a long-running program `exec` it, so
systemd supervises the program itself.
"""

import grp
import json
import os
import pwd
import stat
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

from . import preview
from .backup import make_stores
from .config import Config
from .preview import Layout
from .preview_config import PreviewConfig
from .sites import ActionError

WAIT = 120


def _wait(what: str, ready: Callable[[], bool], timeout: float = WAIT) -> None:
    deadline = time.monotonic() + timeout
    while not ready():
        if time.monotonic() > deadline:
            raise ActionError(f"timed out waiting for {what}")
        time.sleep(0.5)


def _write(path: Path, content: str, mode: int = 0o644) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)
    path.chmod(mode)


def _exec(cmd: list[str], env: dict[str, str] | None = None) -> None:
    os.execvpe(cmd[0], cmd, {**os.environ, **(env or {})})  # noqa: S606


def store(config: Config, cfg: PreviewConfig, layout: Layout, params: dict[str, str]) -> None:
    """Mounts the archive read-only, owned by the preview user, and stays in the foreground."""
    stores = make_stores(config, Path(os.environ.get("CREDENTIALS_DIRECTORY", "/nonexistent")))
    owner = (pwd.getpwnam(cfg.user).pw_uid, grp.getgrnam(cfg.user).gr_gid)
    cmd, env = stores[params["destination"]].mount_command(params["archive"], layout.mnt, owner)
    _exec(list(cmd), dict(env))


def overlay(cfg: PreviewConfig, layout: Layout, params: dict[str, str]) -> None:
    """Overlays the mounted site root with an empty upper layer holding the generated files."""
    lower = layout.mnt / preview.archive_path(Path(params["root"]))
    _wait("the archive to mount", lower.is_dir)
    wp_config = lower / "wp-config.php"
    original = wp_config.read_text()
    preview.db_name(original)  # fail now, not when importing, if the database cannot be named
    p = _params(params, cfg)
    _write(layout.upper / "wp-config.php", preview.with_prelude(original, preview.wp_prelude(p, layout)))
    _write(layout.upper / "wp-content/mu-plugins/muelle-preview.php", preview.MU_PLUGIN)
    for sub in (layout.upper / "wp-content", layout.upper / "wp-content/mu-plugins"):
        sub.chmod(0o755)
    # a backup taken in maintenance mode holds `.maintenance`: hide it (an overlay whiteout is
    # a 0:0 character device) so the preview shows the site, not the maintenance page
    if (lower / ".maintenance").exists():
        os.mknod(layout.upper / ".maintenance", stat.S_IFCHR | 0o600, os.makedev(0, 0))
    options = f"lowerdir={lower},upperdir={layout.upper},workdir={layout.work}"
    subprocess.run(
        ["mount", "-t", "overlay", "overlay", "-o", options, str(layout.merged)],  # noqa: S607
        check=True,
    )


def unoverlay(layout: Layout) -> None:
    subprocess.run(["umount", str(layout.merged)], check=False)  # noqa: S607


def db_prepare(cfg: PreviewConfig, layout: Layout) -> None:
    subprocess.run(
        [
            str(cfg.mariadb / "bin/mariadb-install-db"), "--no-defaults", f"--datadir={layout.db}",
            f"--basedir={cfg.mariadb}", "--auth-root-authentication-method=normal", "--skip-test-db",
        ],
        check=True,
        stdout=subprocess.DEVNULL,
    )  # fmt: skip


def db(layout: Layout) -> None:
    _exec(preview.mariadbd_command(layout))


def import_dump(cfg: PreviewConfig, layout: Layout, params: dict[str, str]) -> None:
    """Creates the database wp-config.php names and loads the archive's dump into it."""
    name = preview.db_name((layout.merged / "wp-config.php").read_text())
    dump = layout.mnt / preview.archive_path(Path(params["dump_dir"])) / "db.sql"
    _wait("the database socket", layout.db_socket.exists, 60)
    client = [str(cfg.mariadb / "bin/mariadb"), "--no-defaults", f"--socket={layout.db_socket}"]
    subprocess.run([*client, "-e", f"CREATE DATABASE `{name}` CHARACTER SET utf8mb4"], check=True)
    with dump.open("rb") as f:
        subprocess.run([*client, name], stdin=f, check=True)


def php(cfg: PreviewConfig, layout: Layout) -> None:
    conf = layout.run / "fpm.conf"
    _write(conf, preview.fpm_conf(layout))
    _exec([str(cfg.php / "bin/php-fpm"), "-F", "-y", str(conf), "-c", str(cfg.php_ini)])


def web(cfg: PreviewConfig, layout: Layout, params: dict[str, str]) -> None:
    conf = layout.run / "nginx.conf"
    for sub in ("body", "fcgi", "proxy", "uwsgi", "scgi"):
        (layout.run / "t" / sub).mkdir(parents=True, exist_ok=True)
    _write(conf, preview.nginx_conf(_params(params, cfg), layout))
    _exec([str(cfg.nginx / "bin/nginx"), "-p", str(layout.run), "-c", str(conf), "-e", "stderr"])


def _params(raw: dict[str, str], cfg: PreviewConfig) -> preview.Params:
    """The Params of a params.json (root-owned, written by the helper: validated again, cheaply)."""
    return preview.Params.validate(
        {
            "site": raw["site"], "archive": raw["archive"], "destination": raw["destination"], "root": raw["root"],
            "dump_dir": raw["dump_dir"], "public_host": raw["public_host"], "origin_host": raw["origin_host"],
            "ttl": preview.MIN_TTL,
        },
        cfg,
        {raw["destination"]},
    )  # fmt: skip


def run(step: str, label: str, config: Config) -> None:
    cfg = config.previews
    if cfg is None:
        raise ActionError("previews are not enabled on this host")
    if not preview.LABEL.fullmatch(label):
        raise ActionError(f"invalid preview label {label!r}")
    layout = Layout(cfg, label)
    params = json.loads(layout.params.read_text())
    match step:
        case "store":
            store(config, cfg, layout, params)
        case "overlay":
            overlay(cfg, layout, params)
        case "unoverlay":
            unoverlay(layout)
        case "db-prepare":
            db_prepare(cfg, layout)
        case "db":
            db(layout)
        case "import":
            import_dump(cfg, layout, params)
        case "php":
            php(cfg, layout)
        case "web":
            web(cfg, layout, params)
        case _:
            raise ActionError(f"unknown step {step!r}")


def main() -> int:
    if len(sys.argv) != 3:
        raise SystemExit("usage: muelle-preview-step <step> <label>")
    try:
        run(sys.argv[1], sys.argv[2], Config.load())
    except (ActionError, subprocess.CalledProcessError, OSError, KeyError) as e:
        print(f"muelle-preview-step {sys.argv[1]}: {e}", file=sys.stderr)
        return 1
    return 0
