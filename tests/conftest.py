from pathlib import Path

import pytest
from hypothesis import settings

from muelle.config import Config

# tests that extract archives touch the disk: their timing varies too much for a deadline
settings.register_profile("muelle", deadline=None)
settings.load_profile("muelle")


@pytest.fixture
def config(tmp_path: Path) -> Config:
    state = tmp_path / "state"
    for sub in ("status", "jobs", "pending", "log", "locks", "index", "inventory"):
        (state / sub).mkdir(parents=True)
    return Config.from_json(
        {
            "domain": "muelle.test",
            "base_dir": str(tmp_path / "www"),
            "state_dir": str(state),
            "max_skew": 300,
            "keep_releases": 2,
            "keep_previews": 2,
            "max_artifact_bytes": 1 << 20,
            "max_extracted_bytes": 1 << 20,
            "max_artifact_files": 100,
            "sites": {
                "demo": {
                    "kind": "static",
                    "domain": "demo.test",
                    "prod_url": "https://demo.test",
                    "capabilities": ["deploy", "inventory"],
                    "deploy": {
                        "repo": "owner/demo",
                        "envs": ["prod", "next", "preview"],
                        "artifact_url_prefix": "https://api.github.com/repos/owner/demo/",
                    },
                    "helper": None,
                },
                "prodonly": {
                    "kind": "static",
                    "domain": None,
                    "prod_url": "https://prodonly.test",
                    "capabilities": ["deploy", "inventory"],
                    "deploy": {
                        "repo": "owner/prodonly",
                        "envs": ["prod"],
                        "artifact_url_prefix": "https://api.github.com/repos/owner/prodonly/",
                    },
                    "helper": None,
                },
                # not deployed from CI: commands about deploys must skip it
                "blog": {
                    "kind": "wordpress",
                    "domain": "blog.test",
                    "prod_url": "https://blog.test",
                    "capabilities": ["inventory"],
                    "deploy": None,
                    "helper": {"user": "wpblog", "socket": str(tmp_path / "blog.sock")},
                    "root": str(tmp_path / "wp"),
                    "app_name": "wpblog",
                },
            },
        }
    )
