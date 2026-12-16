"""Tests for the monitor database operations."""

from datetime import datetime, timedelta

import mongomock
import pytest
from bson import ObjectId

from app import monitor_store
from app.monitor_store import MAX_MONITORS_PER_USER, MonitorLimitError

NOW = datetime(2026, 12, 14, 12, 0, 0)
LATER = NOW + timedelta(minutes=30)
OWNER = ObjectId()
OTHER_OWNER = ObjectId()
CLEANED = {
    "name": "Example",
    "url": "https://example.com",
    "interval_seconds": 300,
    "expected_status": 200,
}
EDITED = {
    "name": "Renamed",
    "url": "https://example.org/health",
    "interval_seconds": 60,
    "expected_status": 204,
}


@pytest.fixture(name="database")
def database_fixture():
    """Return an in-memory Mongo database."""
    return mongomock.MongoClient().db


@pytest.fixture(name="monitor_id")
def monitor_id_fixture(database):
    """Create one monitor for OWNER and return its id."""
    return monitor_store.create_monitor(database, OWNER, CLEANED, NOW)


def add_history(database, monitor_id):
    """Insert one check and one incident for a monitor."""
    database.checks.insert_one({"monitor_id": monitor_id, "ok": True})
    database.incidents.insert_one({"monitor_id": monitor_id, "ended_at": None})


def test_create_sets_starting_fields(database, monitor_id):
    """A new monitor has the form values and the starting worker fields."""
    monitor = database.monitors.find_one({"_id": monitor_id})

    assert monitor == {
        "_id": monitor_id,
        "owner_id": OWNER,
        **CLEANED,
        "paused": False,
        "next_check_at": NOW,
        "consecutive_failures": 0,
        "created_at": NOW,
    }


def test_create_ignores_extra_fields(database):
    """Fields that are not part of the form are not stored."""
    monitor_id = monitor_store.create_monitor(
        database, OWNER, {**CLEANED, "paused": True, "owner_id": OTHER_OWNER}, NOW
    )

    monitor = database.monitors.find_one({"_id": monitor_id})
    assert monitor["owner_id"] == OWNER
    assert monitor["paused"] is False


@pytest.mark.usefixtures("monitor_id")
def test_count_only_counts_owner(database):
    """Each owner's count includes only their monitors."""
    assert monitor_store.count_monitors(database, OWNER) == 1
    assert monitor_store.count_monitors(database, OTHER_OWNER) == 0


def test_create_allows_up_to_limit(database):
    """A user can create exactly the maximum number of monitors."""
    for _ in range(MAX_MONITORS_PER_USER):
        monitor_store.create_monitor(database, OWNER, CLEANED, NOW)

    assert monitor_store.count_monitors(database, OWNER) == MAX_MONITORS_PER_USER


def test_create_refuses_over_limit(database):
    """Creating one more than the maximum raises and inserts nothing."""
    for _ in range(MAX_MONITORS_PER_USER):
        monitor_store.create_monitor(database, OWNER, CLEANED, NOW)

    with pytest.raises(MonitorLimitError):
        monitor_store.create_monitor(database, OWNER, CLEANED, NOW)

    assert monitor_store.count_monitors(database, OWNER) == MAX_MONITORS_PER_USER


def test_limit_is_per_user(database):
    """Another user's monitors do not count toward the limit."""
    for _ in range(MAX_MONITORS_PER_USER):
        monitor_store.create_monitor(database, OTHER_OWNER, CLEANED, NOW)

    monitor_store.create_monitor(database, OWNER, CLEANED, NOW)

    assert monitor_store.count_monitors(database, OWNER) == 1


SAME_INTERVAL = {**EDITED, "interval_seconds": 300}


def test_update_changes_only_form_fields(database, monitor_id):
    """Editing changes the form fields and keeps the schedule and state."""
    database.monitors.update_one(
        {"_id": monitor_id},
        {"$set": {"next_check_at": LATER, "consecutive_failures": 2}},
    )

    assert monitor_store.update_monitor(database, OWNER, monitor_id, SAME_INTERVAL, NOW)

    monitor = database.monitors.find_one({"_id": monitor_id})
    assert {field: monitor[field] for field in SAME_INTERVAL} == SAME_INTERVAL
    assert monitor["next_check_at"] == LATER
    assert monitor["consecutive_failures"] == 2
    assert monitor["paused"] is False
    assert monitor["created_at"] == NOW
    assert monitor["owner_id"] == OWNER


def test_update_ignores_extra_fields(database, monitor_id):
    """Editing does not store fields that are not part of the form."""
    monitor_store.update_monitor(
        database, OWNER, monitor_id, {**EDITED, "owner_id": OTHER_OWNER}, NOW
    )

    assert database.monitors.find_one({"_id": monitor_id})["owner_id"] == OWNER


@pytest.mark.parametrize(
    "owner, target",
    [(OTHER_OWNER, "existing"), (OWNER, "missing")],
)
def test_update_refuses_other_or_missing(database, monitor_id, owner, target):
    """Editing another user's monitor or a missing one changes nothing."""
    target_id = monitor_id if target == "existing" else ObjectId()

    assert not monitor_store.update_monitor(database, owner, target_id, EDITED, NOW)

    assert database.monitors.find_one({"_id": monitor_id})["name"] == CLEANED["name"]


@pytest.mark.parametrize("interval", [5, 10, 60, 900])
def test_changing_the_interval_reschedules_from_now(database, monitor_id, interval):
    """A new interval takes effect one interval from the edit, faster or slower."""
    database.monitors.update_one(
        {"_id": monitor_id}, {"$set": {"next_check_at": LATER}}
    )
    edit_time = NOW + timedelta(minutes=1)

    monitor_store.update_monitor(
        database,
        OWNER,
        monitor_id,
        {**CLEANED, "interval_seconds": interval},
        edit_time,
    )

    monitor = database.monitors.find_one({"_id": monitor_id})
    assert monitor["interval_seconds"] == interval
    assert monitor["next_check_at"] == edit_time + timedelta(seconds=interval)


def test_pause_keeps_schedule(database, monitor_id):
    """Pausing sets paused and leaves next_check_at alone."""
    assert monitor_store.set_paused(database, OWNER, monitor_id, True, LATER)

    monitor = database.monitors.find_one({"_id": monitor_id})
    assert monitor["paused"] is True
    assert monitor["next_check_at"] == NOW


def test_resume_checks_right_away(database, monitor_id):
    """Resuming clears paused and schedules a check for now."""
    monitor_store.set_paused(database, OWNER, monitor_id, True, NOW)

    assert monitor_store.set_paused(database, OWNER, monitor_id, False, LATER)

    monitor = database.monitors.find_one({"_id": monitor_id})
    assert monitor["paused"] is False
    assert monitor["next_check_at"] == LATER


def test_set_paused_refuses_other_user(database, monitor_id):
    """Pausing another user's monitor changes nothing."""
    assert not monitor_store.set_paused(database, OTHER_OWNER, monitor_id, True, NOW)

    assert database.monitors.find_one({"_id": monitor_id})["paused"] is False


def test_toggle_flips_state(database, monitor_id):
    """Toggling pauses a running monitor, then resumes it."""
    assert monitor_store.toggle_pause(database, OWNER, monitor_id, NOW) is True
    assert monitor_store.toggle_pause(database, OWNER, monitor_id, LATER) is False

    monitor = database.monitors.find_one({"_id": monitor_id})
    assert monitor["paused"] is False
    assert monitor["next_check_at"] == LATER


@pytest.mark.parametrize(
    "owner, target",
    [(OTHER_OWNER, "existing"), (OWNER, "missing")],
)
def test_toggle_refuses_other_or_missing(database, monitor_id, owner, target):
    """Toggling another user's monitor or a missing one returns None."""
    target_id = monitor_id if target == "existing" else ObjectId()

    assert monitor_store.toggle_pause(database, owner, target_id, NOW) is None

    assert database.monitors.find_one({"_id": monitor_id})["paused"] is False


def test_delete_removes_monitor_and_history(database, monitor_id):
    """Deleting removes the monitor and its checks and incidents only."""
    other_id = monitor_store.create_monitor(database, OWNER, CLEANED, NOW)
    add_history(database, monitor_id)
    add_history(database, other_id)

    assert monitor_store.delete_monitor(database, OWNER, monitor_id)

    assert database.monitors.find_one({"_id": monitor_id}) is None
    assert database.checks.count_documents({"monitor_id": monitor_id}) == 0
    assert database.incidents.count_documents({"monitor_id": monitor_id}) == 0
    assert database.monitors.find_one({"_id": other_id}) is not None
    assert database.checks.count_documents({"monitor_id": other_id}) == 1
    assert database.incidents.count_documents({"monitor_id": other_id}) == 1


def test_delete_refuses_other_user(database, monitor_id):
    """Deleting another user's monitor keeps it and its history."""
    add_history(database, monitor_id)

    assert not monitor_store.delete_monitor(database, OTHER_OWNER, monitor_id)

    assert database.monitors.find_one({"_id": monitor_id}) is not None
    assert database.checks.count_documents({"monitor_id": monitor_id}) == 1
    assert database.incidents.count_documents({"monitor_id": monitor_id}) == 1


def test_delete_missing_monitor(database):
    """Deleting a monitor that does not exist returns False."""
    assert not monitor_store.delete_monitor(database, OWNER, ObjectId())
