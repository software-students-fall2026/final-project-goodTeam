"""Tests for finding and processing due monitors."""

import logging
from datetime import datetime, timedelta

import mongomock
import pytest

from app.runner import ensure_indexes, run_once

NOW = datetime(2026, 12, 15, 12, 0)
SUCCESS = {"ok": True, "status_code": 200, "response_ms": 120, "error": None}
FAILURE = {"ok": False, "status_code": None, "response_ms": None, "error": "Timeout"}


@pytest.fixture(name="database")
def database_fixture():
    """Return an in-memory Mongo database."""
    return mongomock.MongoClient().db


def add_monitor(database, name="site", **changes):
    """Store a due monitor, with optional changes, and return its id."""
    monitor = {
        "name": name,
        "url": f"http://{name}.example/",
        "interval_seconds": 300,
        "expected_status": 200,
        "paused": False,
        "next_check_at": NOW,
        "consecutive_failures": 0,
        **changes,
    }
    return database.monitors.insert_one(monitor).inserted_id


def next_check_at(database, monitor_id):
    """Return when a monitor will be checked next."""
    return database.monitors.find_one({"_id": monitor_id})["next_check_at"]


def recorder(calls, result=None):
    """Return a fake check that records its arguments."""

    def check(url, expected_status):
        calls.append((url, expected_status))
        return result or SUCCESS

    return check


def test_due_monitor_is_checked_and_stored(database):
    """A due monitor is checked with its own settings and the result is stored."""
    monitor_id = add_monitor(database, expected_status=204)
    calls = []

    run_once(database, NOW, recorder(calls))

    assert calls == [("http://site.example/", 204)]
    stored = database.checks.find_one()
    assert (stored["monitor_id"], stored["checked_at"]) == (monitor_id, NOW)


def test_only_due_unpaused_monitors_are_checked(database):
    """Paused and future monitors are left alone; overdue ones go first."""
    second = timedelta(seconds=1)
    add_monitor(database, "due")
    add_monitor(database, "overdue", next_check_at=NOW - second)
    paused = add_monitor(database, "paused", paused=True)
    future = add_monitor(database, "future", next_check_at=NOW + second)
    calls = []

    run_once(database, NOW, recorder(calls))

    assert [url for url, _ in calls] == [
        "http://overdue.example/",
        "http://due.example/",
    ]
    assert next_check_at(database, paused) == NOW
    assert next_check_at(database, future) == NOW + second


@pytest.mark.parametrize("interval", [5, 10, 60, 300, 900])
def test_next_check_uses_the_interval(database, interval):
    """The next check is one interval later, so it does not run again at once."""
    monitor_id = add_monitor(database, interval_seconds=interval)
    calls = []

    run_once(database, NOW, recorder(calls))
    run_once(database, NOW + timedelta(seconds=interval - 1), recorder(calls))

    assert len(calls) == 1
    assert next_check_at(database, monitor_id) == NOW + timedelta(seconds=interval)

    run_once(database, NOW + timedelta(seconds=interval), recorder(calls))

    assert len(calls) == 2


def test_failing_monitor_does_not_block_the_rest(database, caplog):
    """A crash is logged, the monitor is rescheduled and the others are checked."""
    broken = add_monitor(database, "broken", next_check_at=NOW - timedelta(seconds=9))
    healthy = add_monitor(database, "healthy")

    def check(url, _expected_status):
        if "broken" in url:
            raise RuntimeError("boom")
        return SUCCESS

    run_once(database, NOW, check)

    assert [item["monitor_id"] for item in database.checks.find()] == [healthy]
    assert next_check_at(database, broken) == NOW + timedelta(seconds=300)
    assert str(broken) in caplog.text
    assert "boom" in caplog.text


def test_incomplete_monitor_does_not_block_the_rest(database, caplog):
    """A document without an interval is logged and the others are checked."""
    broken = database.monitors.insert_one(
        {"paused": False, "next_check_at": NOW - timedelta(seconds=9)}
    ).inserted_id
    healthy = add_monitor(database)

    run_once(database, NOW, recorder([]))

    assert [item["monitor_id"] for item in database.checks.find()] == [healthy]
    assert str(broken) in caplog.text


def test_repeated_failures_open_an_incident(database):
    """Three due rounds of failures open one incident at the third."""
    monitor_id = add_monitor(database)
    rounds = [NOW + timedelta(seconds=300 * number) for number in range(3)]

    for now in rounds:
        run_once(database, now, recorder([], FAILURE))

    incident = database.incidents.find_one()
    assert (incident["monitor_id"], incident["started_at"]) == (monitor_id, rounds[2])


def test_real_check_is_the_default(database):
    """Without a check argument, check_url is used."""
    add_monitor(database, url="not a web address")

    run_once(database, NOW)

    assert database.checks.find_one()["error"] == "Invalid address"


def test_indexes_are_created(database):
    """All worker indexes exist, with a 7-day limit on checks; repeating is safe."""
    ensure_indexes(database)
    ensure_indexes(database)

    def keys(collection):
        indexes = collection.index_information().values()
        return [index["key"] for index in indexes if index["key"] != [("_id", 1)]]

    assert keys(database.monitors) == [[("next_check_at", 1)]]
    assert keys(database.checks) == [
        [("monitor_id", 1), ("checked_at", 1)],
        [("checked_at", 1)],
    ]
    assert keys(database.incidents) == [[("monitor_id", 1), ("started_at", 1)]]
    expiry = database.checks.index_information()["checked_at_1"]["expireAfterSeconds"]
    assert expiry == 7 * 24 * 60 * 60


@pytest.mark.parametrize(
    "result, text",
    [
        (SUCCESS, "ok, status 200, 120 ms, error: None"),
        (FAILURE, "failed, status None, None ms, error: Timeout"),
    ],
)
def test_each_check_logs_one_line_without_the_url(database, caplog, result, text):
    """A check logs one line with the monitor's id but not its address."""
    caplog.set_level(logging.INFO)
    monitor_id = add_monitor(database)

    run_once(database, NOW, recorder([], result))

    assert caplog.messages == [f"Checked monitor {monitor_id}: {text}"]
