from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from muelle import agentd
from muelle.agent import Agent
from muelle.config import Config
from muelle.executor import ExecutorError, HttpExecutor, make_executor
from muelle.executor_config import AgentConfig, ExecutorConfig
from muelle.sites import ConfigError

TLS = {"address": "agent.test:8443", "cert": "/c.crt", "key": "/c.key", "server_cert": "/s.crt"}


def test_executor_needs_exactly_a_socket_or_an_address() -> None:
    assert ExecutorConfig.from_json({"socket": "/run/a.sock"}, "e").socket == Path("/run/a.sock")
    for data in ({}, {"socket": "/a", "address": "h:1"}):
        with pytest.raises(ConfigError, match="exactly one"):
            ExecutorConfig.from_json(data, "e")


def test_a_remote_executor_needs_its_certificates_unless_insecure() -> None:
    with pytest.raises(ConfigError, match="required unless insecure"):
        ExecutorConfig.from_json({"address": "agent.test:8443"}, "e")
    assert ExecutorConfig.from_json({"address": "agent.test:8080", "insecure": True}, "e").insecure
    assert ExecutorConfig.from_json(TLS, "e").server_cert == Path("/s.crt")


def test_unknown_keys_are_refused() -> None:
    with pytest.raises(ConfigError, match="unknown keys"):
        ExecutorConfig.from_json({"socket": "/a", "token": "x"}, "e")


def test_listening_with_tls_needs_certificates() -> None:
    base: dict[str, Any] = {"jobs_dir": "/j", "socket": "/s", "listen": "0.0.0.0:8443"}
    with pytest.raises(ConfigError, match="required to listen with TLS"):
        AgentConfig.from_json(base, "agent")
    assert AgentConfig.from_json(base | {"insecure": True}, "agent").listen == "0.0.0.0:8443"
    assert AgentConfig.from_json({"jobs_dir": "/j", "socket": "/s"}, "agent").listen is None


def test_make_executor(config: Config, tmp_path: Path) -> None:
    unix = ExecutorConfig(socket=tmp_path / "a.sock")
    plain = ExecutorConfig(address="127.0.0.1:1", insecure=True)
    cfg = replace(config, executors={"here": unix, "there": plain})
    assert isinstance(make_executor(cfg, "here"), HttpExecutor)
    assert isinstance(make_executor(cfg, "there"), HttpExecutor)
    with pytest.raises(ExecutorError, match=r"unknown executor 'nope' \(known: here, there\)"):
        make_executor(cfg, "nope")


def test_agentd_serves_the_unix_socket(config: Config, tmp_path: Path) -> None:
    cfg = replace(config, agent=AgentConfig(jobs_dir=tmp_path / "jobs", socket=tmp_path / "a.sock"))
    agent, servers = agentd.build(cfg, {})
    try:
        assert isinstance(agent, Agent) and len(servers) == 1
        assert (tmp_path / "jobs").is_dir() and (tmp_path / "a.sock").exists()
    finally:
        for s in servers:
            s.server_close()


def test_agentd_needs_an_agent(config: Config) -> None:
    with pytest.raises(SystemExit, match="no agent"):
        agentd.build(config)
