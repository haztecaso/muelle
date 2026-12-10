import fcntl
from datetime import UTC, datetime
from fnmatch import fnmatchcase
from pathlib import Path

import pytest

from muelle import backup
from muelle.wordpress import WordPressSite


def wp_site(name: str) -> WordPressSite:
    return WordPressSite.from_json(name, {"kind": "wordpress", "root": f"/srv/w/{name}", "app_name": name})


def test_archive_name_and_glob():
    site = wp_site("foo")
    now = datetime(2026, 12, 10, 3, 30, 5, tzinfo=UTC)
    name = backup.archive_name(site, now)
    assert name == "wordpress_foo_20261210T033005Z"
    assert fnmatchcase(name, backup.archive_glob(site))


def test_glob_does_not_match_a_site_that_extends_the_name():  # foo vs foo-1
    foo, foo1 = wp_site("foo"), wp_site("foo-1")
    other = backup.archive_name(foo1, datetime(2026, 12, 10, tzinfo=UTC))
    assert not fnmatchcase(other, backup.archive_glob(foo))


def test_exclude_patterns_exclude_contents_not_the_directory():
    assert backup.exclude_patterns(Path("/srv/w/a.test"), ["wp-content/cache", "wp-content/upgrade/"]) == [
        "srv/w/a.test/wp-content/cache/**",
        "srv/w/a.test/wp-content/upgrade/**",
    ]


def test_locks_are_exclusive_and_released(tmp_path):
    lock = tmp_path / "backups" / "locks" / "a.lock"
    with backup.locked(tmp_path, ["b", "a"]), lock.open("a") as other, pytest.raises(BlockingIOError):
        fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
    with lock.open("a") as other:
        fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
