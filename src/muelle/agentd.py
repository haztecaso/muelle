"""`muelle-agent`: the daemon of the agent role (ADR 0003).

Serves muelle.agent on the unix socket of the host and, with `listen`, on TCP
(mutual TLS unless `insecure`). Jobs left unfinished by a previous run are
marked failed at start. `ACTIONS` is the whole list of what a submitter may ask.
"""

import signal
import sys
import threading
from collections.abc import Mapping
from types import FrameType

from . import agent as agent_mod
from .agent import Action, Agent
from .config import Config
from .executor import split_address
from .jobs import JobStore
from .preview_actions import make as preview_actions

# action name -> action; the features that run on an executor register theirs here
ACTIONS: dict[str, Action] = {}


def build(
    config: Config, actions: Mapping[str, Action] | None = None
) -> tuple[Agent, list[agent_mod.socketserver.BaseServer]]:
    cfg = config.agent
    if cfg is None:
        raise SystemExit("muelle-agent: this host has no agent (services.muelle.agent.enable)")
    cfg.jobs_dir.mkdir(parents=True, exist_ok=True)
    if actions is None:
        actions = ACTIONS | (preview_actions(config.previews) if config.previews else {})
    agent = Agent(JobStore(cfg.jobs_dir), actions, max_skew=cfg.max_skew, workers=cfg.workers)
    agent.recover()
    servers: list[agent_mod.socketserver.BaseServer] = [agent_mod.serve_unix(agent, cfg.socket)]
    if cfg.listen:
        host, port = split_address(cfg.listen)
        if cfg.insecure:
            server = agent_mod.ThreadingHTTPServer((host, port), agent_mod.handler_for(agent))
            server.daemon_threads = True
        else:
            if not (cfg.cert and cfg.key and cfg.client_cert):
                raise SystemExit("muelle-agent: listening with TLS needs cert, key and client_cert")
            ctx = agent_mod.server_context(cfg.cert, cfg.key, cfg.client_cert)
            server = agent_mod.serve_tls(agent, host, port, ctx)
        servers.append(server)
    return agent, servers


def main() -> int:
    agent, servers = build(Config.load())

    def stop(signum: int, frame: FrameType | None) -> None:
        for s in servers:
            threading.Thread(target=s.shutdown).start()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    threads = [threading.Thread(target=s.serve_forever) for s in servers[1:]]
    for t in threads:
        t.start()
    print(f"muelle-agent: serving {len(servers)} listener(s)", file=sys.stderr, flush=True)
    try:
        servers[0].serve_forever()
    finally:
        for t in threads:
            t.join()
        for s in servers:
            s.server_close()
        agent.shutdown()
    return 0
