import shutil
import socket
import ssl
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from muelle import certs
from muelle.agent import Agent, JobContext, serve_tls, serve_unix, server_context
from muelle.executor import ExecutorError, HttpExecutor, LocalExecutor, client_context, wait
from muelle.jobs import JobStore
from muelle.sites import ActionError


def echo(params: dict[str, Any], ctx: JobContext) -> dict[str, Any]:
    ctx.log("echoing")
    if "refuse" in params:
        raise ActionError("refused by the action")
    if "boom" in params:
        raise RuntimeError("secret detail")
    return {"params": params}


ACTIONS = {"echo": echo}


@pytest.fixture
def agent(tmp_path: Path) -> Agent:
    (tmp_path / "jobs").mkdir()
    return Agent(JobStore(tmp_path / "jobs"), ACTIONS, workers=0)


def body(**over: Any) -> dict[str, Any]:
    """A valid submission with the agent's own (real) clock, which the HTTP executors use too."""
    return {"id": "job-00000001", "ts": time.time(), "action": "echo", "params": {}} | over


def test_local_executor_runs_a_job(agent: Agent) -> None:
    ex = LocalExecutor(agent)
    id = ex.submit("echo", {"a": 1})
    record = wait(ex, id, timeout=1)
    assert (record["state"], record["result"]) == ("succeeded", {"params": {"a": 1}})
    assert "echoing" in ex.log(id)


def test_an_action_may_refuse_and_the_error_reaches_the_record(agent: Agent) -> None:
    ex = LocalExecutor(agent)
    record = wait(ex, ex.submit("echo", {"refuse": 1}), timeout=1)
    assert (record["state"], record["error"]) == ("failed", "refused by the action")


def test_unexpected_errors_do_not_leak_to_the_record(agent: Agent) -> None:
    ex = LocalExecutor(agent)
    id = ex.submit("echo", {"boom": 1})
    record = ex.get(id)
    assert record["error"] == "internal error"
    assert "secret detail" in ex.log(id)  # the log, readable by the operator, has the traceback


@pytest.mark.parametrize(
    ("changes", "status"),
    [
        ({"action": "rm"}, 400),
        ({"id": "../x"}, 400),
        ({"ts": time.time() - 3000}, 403),
        ({"ts": time.time() + 3000}, 403),
        ({"ts": "now"}, 400),
        ({"params": []}, 400),
    ],
)
def test_submit_refuses(agent: Agent, changes: dict[str, Any], status: int) -> None:
    from muelle.agent import AgentError

    with pytest.raises(AgentError) as e:
        agent.submit(body(**changes))
    assert e.value.status == status


def test_submit_refuses_extra_keys_and_replays(agent: Agent) -> None:
    from muelle.agent import AgentError

    with pytest.raises(AgentError):
        agent.submit(body() | {"command": "rm -rf /"})
    agent.submit(body())
    with pytest.raises(AgentError) as e:
        agent.submit(body())
    assert e.value.status == 409


def test_recover_fails_the_jobs_of_a_stopped_agent(agent: Agent) -> None:
    agent.jobs.create("job-00000009", "echo", {})
    agent.jobs.start("job-00000009")
    agent.recover()
    assert agent.jobs.get("job-00000009")["error"] == "agent restarted"


def serving(server: Any) -> Iterator[None]:
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    yield
    server.shutdown()
    server.server_close()
    t.join(5)


@pytest.fixture
def unix_executor(agent: Agent, tmp_path: Path) -> Iterator[HttpExecutor]:
    server = serve_unix(agent, tmp_path / "agent.sock")
    yield from _with(server, HttpExecutor.unix(tmp_path / "agent.sock"))


def _with(server: Any, ex: HttpExecutor) -> Iterator[HttpExecutor]:
    for _ in serving(server):
        yield ex


def test_unix_transport(unix_executor: HttpExecutor, tmp_path: Path) -> None:
    id = unix_executor.submit("echo", {"x": 1})
    assert wait(unix_executor, id, timeout=2)["state"] == "succeeded"
    assert "echoing" in unix_executor.log(id)
    assert (tmp_path / "agent.sock").stat().st_mode & 0o777 == 0o660
    with pytest.raises(ExecutorError, match="404"):
        unix_executor.get("job-00000404")
    with pytest.raises(ExecutorError, match="400"):
        unix_executor.submit("rm", {})


def test_unreachable_agent(tmp_path: Path) -> None:
    with pytest.raises(ExecutorError, match="cannot reach"):
        HttpExecutor.unix(tmp_path / "nothing.sock").get("job-00000001")


pytestmark_tls = pytest.mark.skipif(shutil.which("openssl") is None, reason="needs openssl")


@pytestmark_tls
def test_mutual_tls(agent: Agent, tmp_path: Path) -> None:
    for name in ("agent", "main", "other"):
        certs.generate(tmp_path, name, hosts=("127.0.0.1",) if name == "agent" else ())
    server = serve_tls(
        agent, "127.0.0.1", 0, server_context(tmp_path / "agent.crt", tmp_path / "agent.key", tmp_path / "main.crt")
    )
    port = server.server_address[1]

    def client(cert: str = "main", pin: str = "agent") -> HttpExecutor:
        ctx = client_context(tmp_path / f"{cert}.crt", tmp_path / f"{cert}.key", tmp_path / f"{pin}.crt")
        return HttpExecutor.tls(f"127.0.0.1:{port}", ctx)

    for _ in serving(server):
        ok = client()
        assert wait(ok, ok.submit("echo", {"x": 1}), timeout=2)["state"] == "succeeded"
        # a client certificate the agent does not pin
        with pytest.raises(ExecutorError, match="cannot reach"):
            client(cert="other").submit("echo", {})
        # an agent that is not the pinned one
        with pytest.raises(ExecutorError, match="cannot reach"):
            client(pin="other").submit("echo", {})
        assert agent.jobs.unfinished() == []
        assert len(list(agent.jobs.root.glob("*.json"))) == 1


@pytestmark_tls
def test_a_refused_peer_is_one_line_in_the_journal(
    agent: Agent, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for name in ("agent", "main"):
        certs.generate(tmp_path, name, hosts=("127.0.0.1",) if name == "agent" else ())
    server = serve_tls(
        agent, "127.0.0.1", 0, server_context(tmp_path / "agent.crt", tmp_path / "agent.key", tmp_path / "main.crt")
    )
    port = server.server_address[1]
    ctx = ssl.create_default_context(cafile=str(tmp_path / "agent.crt"))  # no client certificate
    for _ in serving(server):
        with (
            pytest.raises(OSError),
            socket.create_connection(("127.0.0.1", port), timeout=2) as raw,
            ctx.wrap_socket(raw, server_hostname="127.0.0.1") as tls,
        ):
            tls.sendall(b"GET / HTTP/1.1\r\nHost: x\r\n\r\n")
            tls.recv(1)
        deadline = time.monotonic() + 3
        err = ""
        while "refused" not in err and time.monotonic() < deadline:
            err += capsys.readouterr().err
            time.sleep(0.05)
    assert err.count("\n") == 1 and err.startswith("muelle-agent: refused a connection from 127.0.0.1: "), err
    assert "Traceback" not in err


def test_address_needs_a_port() -> None:
    with pytest.raises(ExecutorError):
        HttpExecutor.tls("agent.test", ssl.create_default_context())


def test_certificates_are_not_overwritten(tmp_path: Path) -> None:
    if shutil.which("openssl") is None:
        pytest.skip("needs openssl")
    cert, key = certs.generate(tmp_path, "agent")
    assert key.stat().st_mode & 0o777 == 0o600
    with pytest.raises(certs.CertError, match="refusing"):
        certs.generate(tmp_path, "agent")
    with pytest.raises(certs.CertError, match="invalid"):
        certs.generate(tmp_path, "../x")
    assert cert.exists()
