"""Caches under stateDir: the contract of ADR 0002, in one place.

A cache holds the result of something expensive (or that the reader may not
compute) as *facts with timestamps*. What depends on the current time is
computed when reading, by a pure view function of (entry, config, now), never
when writing. Each cache declares how old it may get (`Spec.max_age`); readers
report the age of what they show, and data past that limit is unknown, not good.
A failed refresh keeps the last good value and records the error and the time
of the attempt. Decisions (delete, restore, update) never read a cache.

Files are `<stateDir>/<Spec.directory>/<key>.json`:

    {"version": 1, "generated_at": ..., "attempted_at": ..., "error": null, "data": {...}}

`generated_at` is the last success, `attempted_at` the last attempt. A file of
another version, or an unreadable one, reads as empty: the next refresh rebuilds it.
"""

import fcntl
import json
import sys
from collections.abc import Callable, Collection, Generator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from .config import Config
from .state import write_json_atomic

VERSION = 1
TIME = "%Y-%m-%dT%H:%M:%SZ"

type Clock = Callable[[], datetime]


def utcnow() -> datetime:
    return datetime.now(UTC).replace(microsecond=0)


def format_time(when: datetime) -> str:
    return when.astimezone(UTC).strftime(TIME)


def parse_time(text: object) -> datetime | None:
    """The UTC time in TEXT (as `format_time` writes it); None if it is not one."""
    try:
        return datetime.strptime(str(text), TIME).replace(tzinfo=UTC)
    except ValueError:
        return None


@dataclass(frozen=True)
class Spec:
    """What a cache declares about itself, next to the code that uses it."""

    directory: str  # relative to stateDir
    max_age: timedelta  # older than this is unknown, not good; longer than the refresh period
    refreshed_by: str  # the unit or command whose identity writes it (documentation)
    lock_dir: str = "locks"  # relative to stateDir, writable by the refresher


@dataclass(frozen=True)
class Entry[T]:
    """What a cache holds for one key: the last good value and what happened since."""

    value: T | None
    generated_at: datetime | None
    attempted_at: datetime | None = None
    error: str | None = None

    def age(self, now: datetime) -> timedelta | None:
        return None if self.generated_at is None else max(now - self.generated_at, timedelta(0))

    def fresh(self, now: datetime, max_age: timedelta) -> bool:
        """A value younger than MAX_AGE (a missing one is not fresh)."""
        age = self.age(now)
        return self.value is not None and age is not None and age <= max_age

    def describe(self, now: datetime, max_age: timedelta) -> dict[str, Any]:
        """The `cache` block of what readers print."""
        age = self.age(now)
        return {
            "generated_at": self.generated_at and format_time(self.generated_at),
            "attempted_at": self.attempted_at and format_time(self.attempted_at),
            "age_seconds": None if age is None else int(age.total_seconds()),
            "fresh": self.fresh(now, max_age),
            "error": self.error,
        }


class Cache[T]:
    def __init__(self, config: Config, spec: Spec) -> None:
        self.state_dir = config.state_dir
        self.spec = spec

    @property
    def directory(self) -> Path:
        return self.state_dir / self.spec.directory

    def path(self, key: str) -> Path:
        return self.directory / f"{key}.json"

    def keys(self) -> list[str]:
        return sorted(p.stem for p in self.directory.glob("*.json"))

    def read(self, key: str) -> Entry[T]:
        """The entry of KEY; an empty one if it is missing, unreadable or of another version."""
        empty: Entry[T] = Entry(None, None)
        try:
            raw = json.loads(self.path(key).read_text())
            if not isinstance(raw, dict) or raw.get("version") != VERSION:
                return empty
            error = raw.get("error")
            return Entry(
                raw.get("data"),
                parse_time(raw.get("generated_at")),
                parse_time(raw.get("attempted_at")),
                None if error is None else str(error),
            )
        except OSError, ValueError:
            return empty

    def refresh(self, key: str, collect: Callable[[], T], clock: Clock = utcnow) -> Entry[T]:
        """Runs COLLECT under the key's lock and stores the outcome.

        An exception from COLLECT does not lose the last good value: it is kept, with the error."""
        with self._locked(key):
            previous = self.read(key)
            try:
                value = collect()
            except Exception as e:
                message = str(e) or type(e).__name__
                print(f"muelle: {self.spec.directory}/{key}: {message}", file=sys.stderr)
                entry = Entry(previous.value, previous.generated_at, clock(), message)
            else:
                now = clock()
                entry = Entry(value, now, now, None)
            self._write(key, entry)
            return entry

    def gc(self, alive: Collection[str]) -> list[str]:
        """Removes the entries whose key is not in ALIVE (a removed site); returns their keys."""
        gone = [key for key in self.keys() if key not in alive]
        for key in gone:
            self.path(key).unlink(missing_ok=True)
        return gone

    def _write(self, key: str, entry: Entry[T]) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        write_json_atomic(
            self.path(key),
            {
                "version": VERSION,
                "generated_at": entry.generated_at and format_time(entry.generated_at),
                "attempted_at": entry.attempted_at and format_time(entry.attempted_at),
                "error": entry.error,
                "data": entry.value,
            },
        )

    @contextmanager
    def _locked(self, key: str) -> Generator[None]:
        """One refresh at a time per key, so an older result never overwrites a newer one."""
        lock_dir = self.state_dir / self.spec.lock_dir
        lock_dir.mkdir(parents=True, exist_ok=True)
        with (lock_dir / f"cache-{self.spec.directory.replace('/', '-')}-{key}.lock").open("a") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            yield
