import json
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from helpers import make_config

from muelle.cache import Cache, Entry, Spec, format_time, parse_time

T0 = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
SPEC = Spec("things", timedelta(hours=26), "test")


def clock(when: datetime):
    return lambda: when


def cache(tmp_path: Path) -> Cache[dict[str, Any]]:
    return Cache(make_config(tmp_path), SPEC)


def test_a_missing_entry_is_empty_and_never_fresh(tmp_path: Path) -> None:
    entry = cache(tmp_path).read("a")
    assert entry == Entry(None, None)
    assert not entry.fresh(T0, SPEC.max_age) and entry.age(T0) is None


def test_refresh_stores_the_value_with_its_time_and_reads_it_back(tmp_path: Path) -> None:
    c = cache(tmp_path)
    entry = c.refresh("a", lambda: {"n": 1}, clock(T0))
    assert entry == Entry({"n": 1}, T0, T0, None)
    assert c.read("a") == entry
    raw = json.loads(c.path("a").read_text())
    assert raw == {
        "version": 1,
        "generated_at": "2026-12-10T12:00:00Z",
        "attempted_at": "2026-12-10T12:00:00Z",
        "error": None,
        "data": {"n": 1},
    }


def test_freshness_is_judged_when_reading_against_max_age(tmp_path: Path) -> None:
    entry = cache(tmp_path).refresh("a", lambda: {}, clock(T0))
    assert entry.fresh(T0 + timedelta(hours=26), SPEC.max_age)
    assert not entry.fresh(T0 + timedelta(hours=26, seconds=1), SPEC.max_age)
    assert entry.describe(T0 + timedelta(hours=1), SPEC.max_age)["age_seconds"] == 3600


def test_a_failed_refresh_keeps_the_last_good_value_and_records_the_error(tmp_path: Path) -> None:
    c = cache(tmp_path)
    c.refresh("a", lambda: {"n": 1}, clock(T0))

    def boom() -> dict[str, Any]:
        raise RuntimeError("unreachable")

    later = T0 + timedelta(hours=3)
    entry = c.refresh("a", boom, clock(later))
    assert entry == Entry({"n": 1}, T0, later, "unreachable")
    assert c.read("a") == entry
    described = entry.describe(later, SPEC.max_age)
    assert described["error"] == "unreachable" and described["fresh"] is True


def test_a_first_refresh_that_fails_has_an_error_and_no_value(tmp_path: Path) -> None:
    def boom() -> dict[str, Any]:
        raise ValueError

    entry = cache(tmp_path).refresh("a", boom, clock(T0))
    assert entry == Entry(None, None, T0, "ValueError")
    assert not entry.fresh(T0, SPEC.max_age)


@pytest.mark.parametrize("text", ["not json", "[]", json.dumps({"version": 2, "data": {}}), ""])
def test_unreadable_or_foreign_files_read_as_empty(tmp_path: Path, text: str) -> None:
    c = cache(tmp_path)
    c.directory.mkdir(parents=True)
    c.path("a").write_text(text)
    assert c.read("a") == Entry(None, None)


def test_gc_removes_the_entries_of_keys_that_no_longer_exist(tmp_path: Path) -> None:
    c = cache(tmp_path)
    for key in ("a", "b", "c"):
        c.refresh(key, dict, clock(T0))
    assert c.gc({"a", "c"}) == ["b"]
    assert c.keys() == ["a", "c"]


def test_refreshes_of_one_key_are_serialised(tmp_path: Path) -> None:
    c = cache(tmp_path)
    inside = threading.Event()
    release = threading.Event()
    order: list[str] = []

    def slow() -> dict[str, Any]:
        inside.set()
        assert release.wait(5)
        order.append("slow")
        return {"v": "old"}

    def fast() -> dict[str, Any]:
        order.append("fast")
        return {"v": "new"}

    first = threading.Thread(target=lambda: c.refresh("a", slow, clock(T0)))
    first.start()
    assert inside.wait(5)
    second = threading.Thread(target=lambda: c.refresh("a", fast, clock(T0 + timedelta(seconds=1))))
    second.start()
    second.join(0.2)
    assert second.is_alive(), "the second refresh must wait for the lock"
    release.set()
    first.join()
    second.join()
    assert order == ["slow", "fast"] and c.read("a").value == {"v": "new"}


def test_time_round_trip() -> None:
    assert parse_time(format_time(T0)) == T0
    assert parse_time("garbage") is None
