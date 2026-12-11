import json
import subprocess
from pathlib import Path

import pytest

from muelle.backup_config import Retention
from muelle.store import BorgError, BorgStore


class Run:
    def __init__(self, out="{}", rc=0, err=""):
        self.calls, self.out, self.rc, self.err = [], out, rc, err

    def __call__(self, cmd, **kw):
        self.calls.append((cmd, kw))
        return subprocess.CompletedProcess(cmd, self.rc, self.out, self.err)


def store(run):
    return BorgStore("ssh://u@h.test/./r", {"BORG_PASSCOMMAND": "cat x"}, run=run)


def test_create_builds_the_command():
    run = Run('{"archive": {"name": "n"}}')
    out = store(run).create("n", [Path("/srv/w/a"), Path("/spool/db.sql")], ["fm:srv/w/a/wp-content/cache/*"])
    cmd, kw = run.calls[0]
    assert cmd[:4] == ["borg", "create", "--json", "--compression"]
    assert "--exclude=fm:srv/w/a/wp-content/cache/*" in cmd
    assert cmd[-3:] == ["ssh://u@h.test/./r::n", "/srv/w/a", "/spool/db.sql"]
    assert kw["env"]["BORG_PASSCOMMAND"] == "cat x"
    assert out == {"archive": {"name": "n"}}


def test_create_accepts_warnings_but_not_errors():
    store(Run("{}", rc=1)).create("n", [Path("/a")], [])
    with pytest.raises(BorgError, match="repository does not exist"):
        store(Run("", rc=2, err="repository does not exist")).create("n", [Path("/a")], [])


def test_list_filters_by_glob():
    run = Run(json.dumps({"archives": [{"name": "a"}]}))
    assert store(run).list("wordpress_x_*") == [{"name": "a"}]
    assert run.calls[0][0] == ["borg", "list", "--json", "-a", "wordpress_x_*", "ssh://u@h.test/./r"]


def test_prune_does_not_compact():
    run = Run()
    store(run).prune("g*", Retention(within=None, daily=7, weekly=0, monthly=0, yearly=0))
    assert [c[0] for c in run.calls] == [["borg", "prune", "-a", "g*", "--keep-daily", "7", "ssh://u@h.test/./r"]]


def test_compact_and_delete():
    run = Run()
    store(run).compact()
    store(run).delete("g*")
    assert [c[0] for c in run.calls] == [
        ["borg", "compact", "ssh://u@h.test/./r"],
        ["borg", "delete", "-a", "g*", "ssh://u@h.test/./r"],
    ]


def test_prune_refuses_to_keep_nothing():
    with pytest.raises(BorgError, match="keeps nothing"):
        store(Run()).prune("g*", Retention(within=None, daily=0, weekly=0, monthly=0, yearly=0))


def test_archive_info_and_repo_info():
    run = Run(
        json.dumps(
            {"archives": [{"name": "n", "stats": {"original_size": 5}}], "cache": {"stats": {"unique_csize": 3}}}
        )
    )
    assert store(run).archive_info("n")["stats"] == {"original_size": 5}
    assert store(run).repo_info()["cache"]["stats"] == {"unique_csize": 3}
    assert run.calls[0][0][-1] == "ssh://u@h.test/./r::n"
