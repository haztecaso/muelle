import dataclasses
import hashlib
import io
import tarfile
import zipfile
from typing import Any

from muelle import protocol
from muelle.config import Config


def make_zip(files: dict[str, str], top: str = "dist") -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, content in files.items():
            z.writestr(f"{top}/{name}" if top else name, content)
    return buf.getvalue()


def make_tar(entries: list[tarfile.TarInfo | tuple[str, str]]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        for entry in entries:
            if isinstance(entry, tarfile.TarInfo):
                t.addfile(entry)
            else:
                name, content = entry
                data = content.encode()
                info = tarfile.TarInfo(name)
                info.size = len(data)
                t.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


NOW = 1_800_000_000
SHA = "1" * 40


def deploy(**overrides: Any) -> dict[str, Any]:
    payload = protocol.deploy_payload(
        id="test-0001",
        site="demo",
        env="next",
        branch="main",
        sha=SHA,
        sha256="0" * 64,
        artifact_url="https://api.github.com/repos/owner/demo/actions/artifacts/1/zip",
        token="ghs_dummy",
        ts=NOW,
    )
    payload.update(overrides)
    return payload


def with_deploy(config: Config, site: str, **changes: Any) -> Config:
    """CONFIG with fields of SITE's deploy component replaced."""
    s = config.sites[site]
    new = dataclasses.replace(s, deploy=dataclasses.replace(config.deploy(site), **changes))
    return dataclasses.replace(config, sites=config.sites | {site: new})


def make_config(tmp_path, mode="dump", prune="host", dests=("nas", "cloud"), passphrase=False, ssh_key=False):
    return Config.from_json(
        {
            "domain": "m.test",
            "base_dir": str(tmp_path / "www"),
            "state_dir": str(tmp_path / "state"),
            "max_skew": 300,
            "keep_releases": 3,
            "keep_previews": 3,
            "max_artifact_bytes": 1,
            "max_extracted_bytes": 1,
            "max_artifact_files": 1,
            "sites": {
                "shop": {
                    "kind": "wordpress",
                    "root": "/srv/w/shop.test",
                    "app_name": "wpshop",
                    "capabilities": ["backup"],
                    "helper": {"user": "wpshop", "socket": str(tmp_path / "shop.sock")},
                    "backup": {
                        "maintenance_mode": mode,
                        "excludes": ["wp-content/cache"],
                        "dump_dir": str(tmp_path / "dumps"),
                    },
                }
            },
            "backups": {
                "destinations": {
                    d: {"repo": f"r-{d}", "prune": prune, "passphrase": passphrase, "ssh_key": ssh_key} for d in dests
                },
                "retention": {"within": None, "daily": 7, "weekly": 0, "monthly": 0, "yearly": 0},
                "stale_after_hours": 36,
                "compact_every_days": 7,
            },
        }
    )
