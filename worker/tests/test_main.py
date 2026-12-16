"""Tests for the worker's main loop."""

import logging
from datetime import datetime, timedelta, timezone

import mongomock
import pytest
from pymongo.errors import ServerSelectionTimeoutError

from app import main


class FakeStop:
    """A stop event that records waits and ends after a number of them."""

    def __init__(self, rounds):
        """Allow the given number of rounds."""
        self.rounds = rounds
        self.waits = []

    def is_set(self):
        """Return whether all rounds have been used."""
        return len(self.waits) >= self.rounds

    def wait(self, seconds):
        """Record a wait without sleeping."""
        self.waits.append(seconds)


@pytest.fixture(name="handlers")
def handlers_fixture(monkeypatch):
    """Capture signal handlers instead of installing them."""
    handlers = {}
    monkeypatch.setattr(main.signal, "signal", handlers.__setitem__)
    return handlers


def test_database_comes_from_mongo_uri(monkeypatch):
    """The database named in MONGO_URI is used."""
    monkeypatch.setattr(main, "MongoClient", mongomock.MongoClient)
    monkeypatch.setenv("MONGO_URI", "mongodb://localhost/envdb")

    assert main.get_database().name == "envdb"


def test_rounds_repeat_with_the_current_utc_time(monkeypatch):
    """Each round gets the current UTC time and is followed by a 10 second wait."""
    rounds = []
    monkeypatch.setattr(main, "run_once", lambda *args: rounds.append(args))
    stop = FakeStop(rounds=3)

    main.run_until_stopped("database", stop)

    assert stop.waits == [10, 10, 10]
    assert [database for database, _ in rounds] == ["database"] * 3
    for _, now in rounds:
        assert now.utcoffset() == timedelta(0)
        assert abs(datetime.now(timezone.utc) - now) < timedelta(seconds=5)


def test_database_error_does_not_end_the_loop(monkeypatch, caplog):
    """A round that loses the database is logged and the next one still runs."""
    rounds = []

    def run_once(_database, now):
        rounds.append(now)
        if len(rounds) == 1:
            raise ServerSelectionTimeoutError("no database")

    monkeypatch.setattr(main, "run_once", run_once)

    main.run_until_stopped("database", FakeStop(rounds=2))

    assert len(rounds) == 2
    assert "no database" in caplog.text


@pytest.mark.parametrize("name", ["SIGTERM", "SIGINT"])
def test_main_runs_until_a_signal(monkeypatch, handlers, caplog, name):
    """main creates the indexes, runs rounds and returns after a signal."""
    database = mongomock.MongoClient().db
    number = getattr(main.signal, name)
    rounds = []

    def run_once(used, _now):
        rounds.append(used)
        handlers[number](number, None)

    monkeypatch.setattr(main, "get_database", lambda: database)
    monkeypatch.setattr(main, "run_once", run_once)
    caplog.set_level(logging.INFO)

    main.main()

    assert rounds == [database]
    assert "checked_at_1" in database.checks.index_information()
    assert caplog.messages == ["Worker started", "Worker stopped"]
