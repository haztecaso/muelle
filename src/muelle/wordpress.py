"""WordPress sites (kind `wordpress`, experimental).

WordPress lives in the site's `root`, owned by its system user `app_name`,
whose MariaDB user authenticates through the unix socket. muelle runs as
another user, so everything that touches the site goes through the site
helper (muelle.helper), which runs the actions below as `app_name`.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .sites import Site


@dataclass(frozen=True, kw_only=True)
class WordPressSite(Site):
    """A WordPress site: `root` is its installation, `app_name` its user, pool and database."""

    root: Path
    app_name: str

    @classmethod
    def typed(cls, data: dict[str, Any]) -> dict[str, Any]:
        return {"root": Path(data["root"])} if "root" in data else {}
