import os
from pathlib import Path

import pytest

from muelle import dump


def fake(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, body: str) -> None:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    exe = bin_dir / "mariadb-dump"
    exe.write_text(f"#!/bin/sh\n{body}\n")
    exe.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")


def test_dump_writes_the_file(tmp_path, monkeypatch):
    fake(tmp_path, monkeypatch, 'echo "-- args: $@"; echo "CREATE TABLE t();"')
    dest = tmp_path / "spool" / "db.sql"
    size = dump.mysql_dump("wpa", dest)
    text = dest.read_text()
    assert "--single-transaction" in text and "wpa" in text and "CREATE TABLE" in text
    assert size == dest.stat().st_size
    assert oct(dest.stat().st_mode & 0o777) == "0o600"
    assert not dest.with_name("db.sql.tmp").exists()


def test_failure_leaves_no_file_and_keeps_the_previous_one(tmp_path, monkeypatch):
    dest = tmp_path / "db.sql"
    dest.write_text("previous")
    fake(tmp_path, monkeypatch, 'echo "boom" >&2; exit 2')
    with pytest.raises(dump.DumpError, match="boom"):
        dump.mysql_dump("wpa", dest)
    assert dest.read_text() == "previous"
    assert not dest.with_name("db.sql.tmp").exists()


def test_missing_client(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(dump.DumpError, match="not found"):
        dump.mysql_dump("wpa", tmp_path / "db.sql")
