"""Sites of every kind, as the config JSON describes them.

`Site` holds what every kind shares; each kind subclasses it with its own
fields (`StaticSite` here, `WordPressSite` in muelle.wordpress) and is picked
by the `kind` key (`muelle.config.KINDS`). What muelle does with a site is
composed in, not inherited: `deploy` (builds arrive from CI) and `helper`
(actions run as the site's own user) are optional components.
"""

import stat
from dataclasses import MISSING, dataclass, fields
from pathlib import Path
from typing import TYPE_CHECKING, Any, Self

if TYPE_CHECKING:
    from _typeshed import DataclassInstance


class ConfigError(Exception):
    """The config JSON does not match the dataclasses."""


class ActionError(Exception):
    """A helper action refused its parameters; reported to the caller."""


def build[T: DataclassInstance](cls: type[T], data: dict[str, Any], what: str, **typed: Any) -> T:
    """CLS from DATA, refusing unknown keys and missing required ones. TYPED adds
    or replaces values converted from JSON (tuples, paths, components)."""
    known = {f.name: f for f in fields(cls) if f.init}
    if extra := data.keys() - known.keys():
        raise ConfigError(f"{what}: unknown keys {sorted(extra)}")
    required = {n for n, f in known.items() if f.default is MISSING and f.default_factory is MISSING}
    if missing := required - data.keys() - typed.keys():
        raise ConfigError(f"{what}: missing keys {sorted(missing)}")
    return cls(**(data | typed))


def _tuples(data: dict[str, Any], *keys: str) -> dict[str, Any]:
    return {k: tuple(data[k]) for k in keys if data.get(k) is not None}


@dataclass(frozen=True, kw_only=True)
class Deploy:
    """The `deploy` capability: builds arrive from CI through `/hooks/<site>`."""

    repo: str
    envs: tuple[str, ...]
    artifact_url_prefix: str
    preview_ttl_days: int | None = None
    # next/previews reported at <slot>.<public_apex> instead of <slot>-<site>.<domain>
    public_apex: str | None = None
    # None: any branch may deploy to prod
    prod_branches: tuple[str, ...] | None = ("main",)

    @classmethod
    def from_json(cls, data: dict[str, Any], what: str) -> Self:
        return build(cls, data, what, **_tuples(data, "envs", "prod_branches"))


@dataclass(frozen=True, kw_only=True)
class Helper:
    """The site helper: actions run as USER, requested through SOCKET (muelle.helper)."""

    user: str
    socket: Path

    @classmethod
    def from_json(cls, data: dict[str, Any], what: str) -> Self:
        return build(cls, data, what, **({"socket": Path(data["socket"])} if "socket" in data else {}))


@dataclass(frozen=True, kw_only=True)
class Site:
    """What every kind shares. Abstract: the config holds instances of its subclasses."""

    name: str
    kind: str
    domain: str | None = None
    prod_url: str | None = None
    capabilities: tuple[str, ...] = ()
    deploy: Deploy | None = None
    helper: Helper | None = None

    @classmethod
    def typed(cls, data: dict[str, Any]) -> dict[str, Any]:
        """The kind's own fields converted from JSON; subclasses override it."""
        return {}

    @classmethod
    def from_json(cls, name: str, data: dict[str, Any]) -> Self:
        what = f"sites.{name}"
        deploy, helper = data.get("deploy"), data.get("helper")
        typed = {
            "name": name,
            "capabilities": tuple(data.get("capabilities", ())),
            "deploy": Deploy.from_json(deploy, f"{what}.deploy") if deploy else None,
            "helper": Helper.from_json(helper, f"{what}.helper") if helper else None,
        }
        return build(cls, data, what, **typed | cls.typed(data))


@dataclass(frozen=True, kw_only=True)
class StaticSite(Site):
    """A static site: deployed from CI, served from `<baseDir>/<site>/<slot>/current`."""


def usage(path: Path) -> tuple[int, int]:
    """Bytes and count of the regular files under PATH, symlinks not followed."""
    total = files = 0
    if not path.is_dir():
        return 0, 0
    for root, _, names in path.walk():
        for name in names:
            try:
                st = (root / name).lstat()
            except FileNotFoundError:
                continue
            if stat.S_ISREG(st.st_mode):
                total += st.st_size
                files += 1
    return total, files
