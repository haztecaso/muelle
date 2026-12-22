"""Backup previews: a temporary, isolated copy of a WordPress site as of a backup (ADR 0003).

What a preview is, bottom up (every piece is a unit of `muelle-preview@<label>.target`):

- the archive, `borg mount`ed read-only (`muelle-preview-store@`);
- an overlay with that as its lower layer and an empty upper layer, so WordPress
  can write (sessions, caches) without touching the archive (`-overlay@`); the
  upper layer also holds the generated `wp-config.php` prelude and mu-plugin;
- an ephemeral MariaDB, no network, that imports the dump of the archive
  (`-db@`, `-import@`);
- php-fpm with `PrivateNetwork=yes`: nothing a plugin sends (mail, webhooks,
  payments, phone-home) leaves the host (`-php@`);
- an nginx instance on a unix socket that the host's nginx proxies to (`-web@`).

The *label* names it everywhere (`<site>-<hash of the archive>`: also the first
DNS label of its URL). This module is the pure part: validation, labels, the
generated files and the records. `previewd` does the privileged part and
`preview_steps` the unit steps.

A preview's record (`<scratch>/records/<label>.json`) is a *record* in the sense
of ADR 0002: what is left of it is computed when read (`remaining`).
"""

import hashlib
import json
import re
import shlex
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any

from .preview_config import PreviewConfig
from .sites import ActionError
from .state import write_json_atomic

NAME = r"[a-z0-9]+(?:-[a-z0-9]+)*"
ARCHIVE = re.compile(rf"(?P<kind>wordpress)_(?P<site>{NAME})_(?P<stamp>\d{{8}}T\d{{6}}Z)")
LABEL_HASH = 6  # hex digits: short, and a collision (1 in 16 million per pair) is caught when starting
LABEL = re.compile(rf"{NAME}-[0-9a-f]{{{LABEL_HASH}}}")
HOST = re.compile(r"[a-z0-9]+(?:[.-][a-z0-9]+)*")
MIN_TTL = 60
STATES = ("starting", "ready")


def label_for(site: str, archive: str) -> str:
    """The label of SITE's preview of ARCHIVE: DNS-safe (at most 63 characters) and always the same for
    the same archive, so that starting it twice finds the first one. The date is in the banner."""
    m = ARCHIVE.fullmatch(archive)
    if not m or m["site"] != site:
        raise ActionError(f"archive {archive!r} is not a wordpress archive of site {site!r}")
    label = f"{site}-{hashlib.sha256(archive.encode()).hexdigest()[:LABEL_HASH]}"
    if len(label) > 63:
        raise ActionError(f"site name {site!r} is too long for a preview host name")
    return label


def _abs(value: object, what: str) -> Path:
    if not isinstance(value, str) or not value.startswith("/"):
        raise ActionError(f"{what} must be an absolute path")
    path = PurePosixPath(value)
    if ".." in path.parts or path == PurePosixPath("/"):
        raise ActionError(f"{what} must not contain '..' or be the root")
    if not re.fullmatch(r"[A-Za-z0-9._/+@-]+", value):  # also keeps `,` and `:` out of mount options
        raise ActionError(f"{what} has characters that are not allowed in a preview path")
    return Path(path)


@dataclass(frozen=True, kw_only=True)
class Params:
    """A validated request to start a preview: only values muelle itself generates or checks."""

    site: str
    archive: str
    destination: str
    root: Path
    dump_dir: Path
    public_host: str
    origin_host: str
    ttl: int

    @property
    def label(self) -> str:
        return label_for(self.site, self.archive)

    @classmethod
    def validate(cls, raw: dict[str, Any], config: PreviewConfig, destinations: set[str]) -> Params:
        keys = {"site", "archive", "destination", "root", "dump_dir", "public_host", "origin_host", "ttl"}
        if raw.keys() != keys:
            raise ActionError(f"params must be exactly {sorted(keys)}")
        site, archive, destination = raw["site"], raw["archive"], raw["destination"]
        if not all(isinstance(v, str) for v in (site, archive, destination, raw["public_host"], raw["origin_host"])):
            raise ActionError("site, archive, destination and hosts must be strings")
        label = label_for(site, archive)
        if destination not in destinations:
            raise ActionError(f"unknown backup destination {destination!r}")
        ttl = raw["ttl"]
        if isinstance(ttl, bool) or not isinstance(ttl, int) or not MIN_TTL <= ttl <= config.max_ttl:
            raise ActionError(f"ttl must be between {MIN_TTL} and {config.max_ttl} seconds")
        public_host, origin_host = raw["public_host"], raw["origin_host"]
        if not HOST.fullmatch(public_host) or not public_host.startswith(f"{label}."):
            raise ActionError(f"public_host must be {label}.<domain>")
        if not HOST.fullmatch(origin_host):
            raise ActionError("origin_host is not a host name")
        return cls(
            site=site, archive=archive, destination=destination,
            root=_abs(raw["root"], "root"), dump_dir=_abs(raw["dump_dir"], "dump_dir"),
            public_host=public_host, origin_host=origin_host, ttl=ttl,
        )  # fmt: skip


@dataclass(frozen=True)
class Layout:
    """Where a preview keeps things: scratch on disk (the writable layer, the database), runtime in tmpfs."""

    config: PreviewConfig
    label: str

    @property
    def scratch(self) -> Path:
        return self.config.scratch_dir / self.label

    @property
    def run(self) -> Path:
        return self.config.run_dir / self.label

    @property
    def mnt(self) -> Path:
        return self.scratch / "mnt"

    @property
    def merged(self) -> Path:
        return self.scratch / "merged"

    @property
    def upper(self) -> Path:
        return self.scratch / "upper"

    @property
    def work(self) -> Path:
        return self.scratch / "work"

    @property
    def db(self) -> Path:
        return self.scratch / "db"

    @property
    def record(self) -> Path:
        return self.config.scratch_dir / "records" / f"{self.label}.json"

    @property
    def params(self) -> Path:
        return self.run / "params.json"

    @property
    def status(self) -> Path:
        return self.run / "status.json"

    @property
    def db_socket(self) -> Path:
        return self.run / "db.sock"

    @property
    def php_socket(self) -> Path:
        return self.run / "php.sock"

    @property
    def web_socket(self) -> Path:
        return self.run / "web.sock"

    @property
    def target(self) -> str:
        return f"muelle-preview@{self.label}.target"

    @property
    def units(self) -> tuple[str, ...]:
        """The services of the preview, in the order they stop. Stopping the target alone returns
        before they have stopped (it is ordered after them), and what they use must not be removed
        until then."""
        return tuple(
            f"muelle-preview-{n}@{self.label}.service" for n in ("web", "php", "import", "overlay", "db", "store")
        )


def archive_path(path: Path) -> str:
    """PATH as borg stores it: absolute, without the leading slash."""
    return str(path).lstrip("/")


# --- records ---------------------------------------------------------------


@dataclass(frozen=True, kw_only=True)
class Record:
    label: str
    site: str
    archive: str
    destination: str
    public_host: str
    origin_host: str
    state: str
    created: str
    expires: str

    def view(self, now: datetime | None = None) -> dict[str, Any]:
        """The record with what depends on the clock computed now, not when it was written."""
        expires = datetime.strptime(self.expires, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
        remaining = int((expires - (now or datetime.now(UTC))).total_seconds())
        return asdict(self) | {"remaining": max(remaining, 0), "expired": remaining <= 0}


def read_record(path: Path) -> Record | None:
    try:
        return Record(**json.loads(path.read_text()))
    except OSError, ValueError, TypeError:
        return None


def write_record(layout: Layout, record: Record) -> None:
    layout.record.parent.mkdir(parents=True, exist_ok=True)
    write_json_atomic(layout.record, asdict(record))


def new_record(params: Params, state: str, now: datetime) -> Record:
    from datetime import timedelta

    return Record(
        label=params.label, site=params.site, archive=params.archive, destination=params.destination,
        public_host=params.public_host, origin_host=params.origin_host, state=state,
        created=now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        expires=(now + timedelta(seconds=params.ttl)).strftime("%Y-%m-%dT%H:%M:%SZ"),
    )  # fmt: skip


def status_json(record: Record) -> str:
    """What the banner of a preview reads (`/__muelle/preview.json`): the facts, not the time left."""
    return json.dumps(
        {"site": record.site, "archive": record.archive, "created": record.created, "expires": record.expires}
    )


# --- generated files -------------------------------------------------------

PRELUDE_MARK = "// muelle preview prelude"
QUIET_REDEFINES = (
    "set_error_handler(function ($n, $s) {"
    " return (bool) preg_match('/^Constant \\w+ already defined/', $s); }, E_WARNING);"
)


def wp_prelude(params: Params, layout: Layout) -> str:
    """PHP that goes first in wp-config.php: constants defined here win over the original's
    (a second define() only warns), so the original file is never parsed or edited. The warning
    would fill the journal on every request, so a handler drops just that one until the
    must-use plugin, which loads after wp-config.php, takes the handler off again."""
    q = lambda v: "'" + str(v).replace("\\", "\\\\").replace("'", "\\'") + "'"  # noqa: E731
    url = f"https://{params.public_host}"
    consts = {
        "DB_HOST": f"localhost:{layout.db_socket}",
        "WP_HOME": url,
        "WP_SITEURL": url,
        "WP_ENVIRONMENT_TYPE": "staging",
        "DISALLOW_FILE_MODS": "true",
        "DISALLOW_FILE_EDIT": "true",
        "AUTOMATIC_UPDATER_DISABLED": "true",
        "DISABLE_WP_CRON": "true",
        "WP_CACHE": "false",
        "COOKIE_DOMAIN": "false",
        "FORCE_SSL_ADMIN": "false",
    }
    lines = [PRELUDE_MARK, QUIET_REDEFINES]
    for name, value in consts.items():
        lines.append(f"define({q(name)}, {value if value in ('true', 'false') else q(value)});")
    lines.append("$_SERVER['HTTPS'] = 'on';")
    return "\n".join(lines) + "\n"


def with_prelude(original: str, prelude: str) -> str:
    """ORIGINAL (a wp-config.php) with PRELUDE right after its opening tag."""
    if not original.startswith("<?php"):
        raise ActionError("wp-config.php does not start with <?php")
    head, _, rest = original.partition("\n")
    return f"{head}\n{prelude}{rest}"


def db_name(wp_config: str) -> str:
    m = re.search(r"""define\(\s*['"]DB_NAME['"]\s*,\s*['"]([A-Za-z0-9_$-]{1,64})['"]\s*\)""", wp_config)
    if not m:
        raise ActionError("cannot find a plain DB_NAME in wp-config.php")
    return m[1]


MU_PLUGIN = """<?php
/* Plugin Name: muelle backup preview
 * A preview is temporary and cut off from the network: nothing it does leaves the host, so people keep
 * the permissions they have on the real site. This only stops mail and automatic updates. */
restore_error_handler(); // the prelude's, which hid the original wp-config.php redefining its constants
foreach (['pre_wp_mail' => '__return_true', 'automatic_updater_disabled' => '__return_true'] as $hook => $fn) {
    add_filter($hook, $fn);
}
"""


def fpm_conf(layout: Layout) -> str:
    return f"""[global]
daemonize = no
error_log = syslog
[preview]
listen = {layout.php_socket}
listen.mode = 0660
pm = static
pm.max_children = 4
pm.max_requests = 500
catch_workers_output = yes
clear_env = yes
php_admin_value[error_log] = "stderr"
php_admin_flag[log_errors] = yes
php_admin_flag[allow_url_fopen] = off
"""


def nginx_conf(params: Params, layout: Layout) -> str:
    cfg = layout.config
    run = layout.run
    return f"""daemon off;
pid {run}/nginx.pid;
error_log stderr warn;
events {{ worker_connections 256; }}
http {{
  access_log off;
  include {cfg.nginx}/conf/mime.types;
  default_type application/octet-stream;
  client_body_temp_path {run}/t/body;
  fastcgi_temp_path {run}/t/fcgi;
  proxy_temp_path {run}/t/proxy;
  uwsgi_temp_path {run}/t/uwsgi;
  scgi_temp_path {run}/t/scgi;
  client_max_body_size 64m;
  server {{
    listen unix:{layout.web_socket};
    root {layout.merged};
    index index.php;
    add_header X-Muelle-Origin {params.origin_host} always;
    location = /__muelle/preview.json {{
      default_type application/json;
      alias {layout.status};
    }}
    location / {{ try_files $uri $uri/ /index.php?$args; }}
    location ~ \\.php$ {{
      include {cfg.nginx}/conf/fastcgi_params;
      fastcgi_param SCRIPT_FILENAME $document_root$fastcgi_script_name;
      fastcgi_param HTTPS on;
      fastcgi_read_timeout 120s;
      fastcgi_pass unix:{layout.php_socket};
    }}
    location ~ /\\.(?!well-known) {{ deny all; }}
  }}
}}
"""


def mariadbd_command(layout: Layout) -> list[str]:
    cfg = layout.config
    return [
        str(cfg.mariadb / "bin/mariadbd"), "--no-defaults", f"--datadir={layout.db}", f"--basedir={cfg.mariadb}",
        "--skip-networking", "--skip-grant-tables", f"--socket={layout.db_socket}",
        "--innodb-buffer-pool-size=64M", "--character-set-server=utf8mb4",
    ]  # fmt: skip


def quoted(cmd: list[str]) -> str:
    return " ".join(shlex.quote(c) for c in cmd)


def now() -> datetime:
    return datetime.now(UTC).replace(microsecond=0)
