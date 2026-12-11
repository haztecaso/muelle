"""The actions of an agent that serves previews: what the main host may ask, nothing more.

Each forwards its parameters to the privileged helper (muelle.previewd), which
validates them; the agent itself never runs anything with them.
"""

from pathlib import Path
from typing import Any

from . import previewd
from .agent import Action, JobContext
from .preview_config import PreviewConfig


def make(cfg: PreviewConfig) -> dict[str, Action]:
    def call(action: str, params: dict[str, Any], ctx: JobContext) -> dict[str, Any]:
        ctx.log(f"preview helper: {action}")
        result = previewd.request(Path(cfg.socket), action, params)
        ctx.log("done")
        return result

    return {
        "preview.start": lambda params, ctx: call("up", params, ctx),
        "preview.stop": lambda params, ctx: call("down", {"label": params.get("label")}, ctx),
        "preview.extend": lambda params, ctx: call(
            "extend", {"label": params.get("label"), "seconds": params.get("seconds")}, ctx
        ),
        "preview.list": lambda params, ctx: call("list", {}, ctx),
    }
