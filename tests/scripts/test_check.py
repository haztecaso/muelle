import json
import subprocess
from pathlib import Path

import pytest

from .conftest import load_script

check = load_script("check")


def make(name: str, tier: int = 0, files: str | None = None, run: str = "true", **extra: object) -> object:
    return check.Check(name=name, tier=tier, cost="instant", files=files, run=run, description="d", when="w", **extra)


def test_real_manifest_is_valid() -> None:
    checks = check.load_manifest()
    assert {c.name for c in checks} >= {"backlog", "pytest", "vm"}
    assert all(c.hook is None or c.tier == 0 for c in checks)


@pytest.mark.parametrize(
    "bad",
    [
        {"name": "Bad Name"},
        {"tier": 4},
        {"cost": "eternal"},
        {"files": "("},  # not a regular expression
        {"hook": "pre-push"},
        {"hook": "pre-commit", "tier": 1},
        {"unknown": 1},
    ],
)
def test_check_validation(bad: dict[str, object]) -> None:
    base = {"name": "x", "tier": 0, "cost": "instant", "run": "true", "description": "d", "when": "w"}
    with pytest.raises(ValueError):
        check.Check.model_validate({**base, **bad})


def test_manifest_rejects_duplicates() -> None:
    entry = {"name": "x", "tier": 0, "cost": "instant", "run": "true", "description": "d", "when": "w"}
    with pytest.raises(ValueError, match="duplicated"):
        check.Manifest.model_validate({"check": [entry, entry]})


def test_selection_follows_the_files_touched() -> None:
    checks = [
        make("backlog", files=r"^backlog/"),
        make("py", tier=1, files=r"\.py$"),
        make("always", tier=1),
        make("slow", tier=3, files=r"^src/"),
        make("message", hook="commit-msg"),
    ]

    def names(files: list[str], cap: int = 3, everything: bool = False) -> list[str]:
        return [c.name for c in check.select(checks, files, cap, everything)]

    assert names(["backlog/inbox/001-a.md"]) == ["backlog", "always"]  # a backlog edit needs no python checks
    assert names(["src/a.py"]) == ["py", "always", "slow"]
    assert names(["src/a.py"], cap=1) == ["py", "always"]
    assert names([]) == []
    assert names([], everything=True) == ["backlog", "py", "always", "slow"]  # hook-only checks never run here


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True)

    git("init", "-b", "main")
    git("config", "user.email", "t@example.test")
    git("config", "user.name", "t")
    (tmp_path / "checks.toml").write_text(
        '[[check]]\nname = "py"\ntier = 1\ncost = "instant"\nfiles = \'\\.py$\'\n'
        'run = "echo ran >> ran.log"\ndescription = "d"\nwhen = "w"\n'
        '[[check]]\nname = "docs"\ntier = 2\ncost = "instant"\nfiles = \'^docs/\'\n'
        'run = "echo docs >> ran.log"\ndescription = "d"\nwhen = "w"\n'
    )
    (tmp_path / ".gitignore").write_text("ran.log\n")
    git("add", "-A")
    git("commit", "-m", "chore: init")
    monkeypatch.setattr(check, "ROOT", tmp_path)
    monkeypatch.setattr(check, "MANIFEST", tmp_path / "checks.toml")
    return tmp_path


def commit(repo: Path, name: str, branch: str | None = None) -> str:
    def git(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True).stdout.strip()

    if branch:
        git("switch", "-c", branch)
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x\n")
    git("add", "-A")
    git("commit", "-m", f"feat: add {name}")
    return git("rev-parse", "HEAD")


def ran(repo: Path) -> list[str]:
    log = repo / "ran.log"
    return log.read_text().split() if log.exists() else []


def test_run_selects_by_changed_files_and_remembers_results(repo: Path) -> None:
    commit(repo, "a.py", branch="work")
    assert check.main(["run"]) == 0
    assert ran(repo) == ["ran"]
    assert check.main(["run"]) == 0  # the same tree: nothing runs again
    assert ran(repo) == ["ran"]
    assert check.main(["run", "--force"]) == 0
    assert ran(repo) == ["ran", "ran"]


def test_run_does_not_remember_results_of_a_dirty_tree(repo: Path) -> None:
    commit(repo, "a.py", branch="work")
    (repo / "scratch.txt").write_text("untracked")
    assert check.main(["run"]) == 0
    assert check.main(["run"]) == 0
    assert ran(repo) == ["ran", "ran"]


def test_run_stops_at_the_tier_and_says_what_is_left(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    commit(repo, "docs/a.md", branch="work")
    assert check.main(["run"]) == 0
    assert ran(repo) == []
    assert "docs" in capsys.readouterr().err
    assert check.main(["run", "--tier", "2"]) == 0
    assert ran(repo) == ["docs"]


def test_run_fails_when_a_check_fails(repo: Path) -> None:
    (repo / "checks.toml").write_text(
        '[[check]]\nname = "bad"\ntier = 1\ncost = "instant"\nrun = "exit 3"\ndescription = "d"\nwhen = "w"\n'
    )
    commit(repo, "a.py", branch="work")
    assert check.main(["run"]) == 1
    assert check.main(["run", "--name", "nope"]) == 1


def test_gate_requires_and_runs_the_checks_for_a_push_to_main(repo: Path) -> None:
    sha = commit(repo, "docs/a.md", branch="work")
    base = subprocess.run(["git", "rev-parse", "main"], cwd=repo, capture_output=True, text=True).stdout.strip()
    # a branch push is capped at tier 1: the docs check (tier 2) is not required
    assert check.main(["gate", "--to", sha, "--remote-ref", "refs/heads/work"]) == 0
    assert ran(repo) == []
    # a push to main requires it, and runs it because the tree is the one checked out
    assert check.main(["gate", "--to", sha, "--remote-ref", "refs/heads/main", "--remote-sha", base]) == 0
    assert ran(repo) == ["docs"]
    assert check.main(["gate", "--to", sha, "--remote-ref", "refs/heads/main", "--remote-sha", base]) == 0
    assert ran(repo) == ["docs"]  # stamped: not run twice


def test_gate_refuses_a_commit_that_is_not_checked_out(repo: Path) -> None:
    base = subprocess.run(["git", "rev-parse", "main"], cwd=repo, capture_output=True, text=True).stdout.strip()
    sha = commit(repo, "docs/a.md", branch="work")
    commit(repo, "docs/b.md")
    code = check.main(["gate", "--to", sha, "--remote-ref", "refs/heads/main", "--remote-sha", base])
    assert code == 1
    assert ran(repo) == []


def test_gate_requires_everything_for_a_tag(repo: Path) -> None:
    sha = commit(repo, "readme.txt", branch="work")
    assert check.main(["gate", "--to", sha, "--remote-ref", "refs/tags/v1.0.0"]) == 0
    assert sorted(ran(repo)) == ["docs", "ran"]


def test_stamp_is_keyed_by_tree(repo: Path) -> None:
    tree = check.git("rev-parse", "HEAD^{tree}")
    check.write_stamp(tree, {"a", "b"})
    assert check.read_stamp(tree) == {"a", "b"}
    assert json.loads(check.stamp_file(tree).read_text()) == ["a", "b"]
    assert check.read_stamp("0" * 40) == set()


def test_run_skip_and_min_tier(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert check.main(["run", "--all", "--tier", "3", "--min-tier", "2", "--dry-run"]) == 0
    assert capsys.readouterr().out.split()[:1] == ["docs"]
    assert check.main(["run", "--all", "--tier", "3", "--skip", "docs", "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "py" in out and "docs" not in out
    assert check.main(["run", "--all", "--skip", "nope", "--dry-run"]) == 1
