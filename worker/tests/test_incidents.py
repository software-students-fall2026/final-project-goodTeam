"""Tests for storing checks and tracking incidents."""

from datetime import datetime, timedelta

import mongomock
import pytest

from app import incidents
from app.incidents import record_result

START = datetime(2026, 12, 15, 12, 0)
SUCCESS = {"ok": True, "status_code": 200, "response_ms": 120, "error": None}


def failed(error="Timeout"):
    """Return a failed check result."""
    return {"ok": False, "status_code": None, "response_ms": None, "error": error}


def minute(number):
    """Return the time a number of minutes after the start."""
    return START + timedelta(minutes=number)


@pytest.fixture(name="database")
def database_fixture():
    """Return an in-memory Mongo database."""
    return mongomock.MongoClient().db


@pytest.fixture(name="monitor")
def monitor_fixture(database):
    """Return a stored monitor that has no failures."""
    return add_monitor(database)


def add_monitor(database):
    """Store a monitor and return it."""
    monitor = {"name": "Site", "consecutive_failures": 0}
    database.monitors.insert_one(monitor)
    return monitor


def record_all(database, monitor, results):
    """Record results one minute apart, always passing the same monitor copy."""
    for number, result in enumerate(results):
        record_result(database, monitor, result, minute(number))


def failure_count(database, monitor):
    """Return the stored failure count of a monitor."""
    return database.monitors.find_one({"_id": monitor["_id"]})["consecutive_failures"]


@pytest.mark.parametrize("result", [SUCCESS, failed()])
def test_check_is_stored(database, monitor, result):
    """Every result is stored with its monitor and time."""
    record_result(database, monitor, result, START)

    assert list(database.checks.find({}, {"_id": 0})) == [
        {"monitor_id": monitor["_id"], "checked_at": START, **result}
    ]


@pytest.mark.parametrize("failures", [1, 2])
def test_few_failures_open_nothing(database, monitor, failures):
    """One or two failures are counted but open no incident."""
    record_all(database, monitor, [failed()] * failures)

    assert failure_count(database, monitor) == failures
    assert database.incidents.count_documents({}) == 0


def test_third_failure_opens_incident(database, monitor):
    """The third failure in a row opens an incident."""
    record_all(database, monitor, [failed("a"), failed("b"), failed("c")])

    assert list(database.incidents.find({}, {"_id": 0})) == [
        {
            "monitor_id": monitor["_id"],
            "started_at": minute(2),
            "ended_at": None,
            "last_error": "c",
        }
    ]


def test_later_failure_updates_open_incident(database, monitor):
    """A fourth failure opens no second incident and only updates the error."""
    record_all(database, monitor, [failed("old")] * 3 + [failed("new")])

    stored = list(database.incidents.find())
    assert len(stored) == 1
    assert stored[0]["last_error"] == "new"
    assert stored[0]["started_at"] == minute(2)


def test_success_closes_incident(database, monitor):
    """A success ends the incident, keeps its error and resets the count."""
    record_all(database, monitor, [failed()] * 3 + [SUCCESS])

    incident = database.incidents.find_one()
    assert incident["ended_at"] == minute(3)
    assert incident["last_error"] == "Timeout"
    assert failure_count(database, monitor) == 0


def test_success_restarts_the_count(database, monitor):
    """Failures separated by a success do not add up."""
    record_all(database, monitor, [failed(), failed(), SUCCESS, failed(), failed()])

    assert failure_count(database, monitor) == 2
    assert database.incidents.count_documents({}) == 0


def test_second_outage_opens_new_incident(database, monitor):
    """A closed incident is never changed by a later outage or recovery."""
    outage = [failed()] * 3 + [SUCCESS]
    record_all(database, monitor, outage + outage)

    ended = [item["ended_at"] for item in database.incidents.find().sort("started_at")]
    assert ended == [minute(3), minute(7)]


def test_monitors_are_independent(database, monitor):
    """Results of one monitor leave another monitor's incident alone."""
    other = add_monitor(database)
    record_all(database, monitor, [failed()] * 3)

    record_result(database, other, SUCCESS, minute(5))
    record_result(database, other, failed("other"), minute(6))

    incident = database.incidents.find_one()
    assert database.incidents.count_documents({}) == 1
    assert (incident["ended_at"], incident["last_error"]) == (None, "Timeout")
    assert failure_count(database, monitor) == 3


@pytest.mark.parametrize("result", [SUCCESS, failed()])
def test_deleted_monitor_leaves_nothing_behind(database, monitor, result):
    """A monitor deleted during its check gets no check, incident or copy."""
    database.monitors.delete_one({"_id": monitor["_id"]})

    record_all(database, monitor, [result] * 3)

    assert database.monitors.count_documents({}) == 0
    assert database.checks.count_documents({}) == 0
    assert database.incidents.count_documents({}) == 0


@pytest.mark.parametrize(
    "earlier_failures, result",
    [(0, SUCCESS), (0, failed()), (2, failed()), (3, failed()), (3, SUCCESS)],
)
def test_monitor_deleted_mid_call_leaves_nothing_behind(
    database, monitor, monkeypatch, earlier_failures, result
):
    """A delete between the first update and the writes leaves no orphans."""
    other = add_monitor(database)
    record_all(database, other, [failed()] * 3)
    record_all(database, monitor, [failed()] * earlier_failures)
    update_failure_count = incidents.update_failure_count

    def update_then_delete(*args):
        failures = update_failure_count(*args)
        database.monitors.delete_one({"_id": monitor["_id"]})
        database.checks.delete_many({"monitor_id": monitor["_id"]})
        database.incidents.delete_many({"monitor_id": monitor["_id"]})
        return failures

    monkeypatch.setattr(incidents, "update_failure_count", update_then_delete)
    record_result(database, monitor, result, minute(9))

    assert database.monitors.count_documents({"_id": monitor["_id"]}) == 0
    assert database.checks.count_documents({"monitor_id": monitor["_id"]}) == 0
    assert database.incidents.count_documents({"monitor_id": monitor["_id"]}) == 0
    assert database.checks.count_documents({"monitor_id": other["_id"]}) == 3
    assert database.incidents.count_documents({"monitor_id": other["_id"]}) == 1
