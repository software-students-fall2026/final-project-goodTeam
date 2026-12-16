"""Tests for the pages that add, edit, pause and delete monitors."""

import re
from datetime import datetime, timedelta

import pytest
from bson import ObjectId

from app import monitor_store, monitors

NOW = datetime(2026, 12, 15, 12, 0, 0)
LATER = datetime(2026, 12, 15, 12, 5, 0)
FORM = {
    "name": "Example",
    "url": "https://example.com",
    "interval_seconds": "60",
    "expected_status": "204",
}
MONITOR_ROUTES = [
    ("get", "edit"),
    ("post", "edit"),
    ("post", "pause"),
    ("post", "delete"),
]


@pytest.fixture(autouse=True)
def fixed_now(monkeypatch):
    """Make the routes see a known time."""
    monkeypatch.setattr(monitors, "utcnow", lambda: NOW)


def add_monitor(database, owner_id, **fields):
    """Insert a monitor for the user id and return its id."""
    document = {
        "owner_id": ObjectId(owner_id),
        "name": "Old name",
        "url": "https://old.example.com",
        "interval_seconds": 900,
        "expected_status": 301,
        "paused": False,
        "next_check_at": LATER,
        "consecutive_failures": 2,
        "created_at": NOW,
    }
    document.update(fields)
    return database.monitors.insert_one(document).inserted_id


def error_for(page, name):
    """Return the visible error above a field, or None if it is hidden."""
    match = re.search(rf'<p class="error" id="{name}-error"([^>]*)>([^<]*)</p>', page)
    assert match, name
    return None if "hidden" in match.group(1) else match.group(2)


@pytest.mark.parametrize("method, action", MONITOR_ROUTES)
def test_monitor_routes_need_a_login(client, database, method, action):
    """Logged-out requests go to the login page and change nothing."""
    monitor_id = add_monitor(database, ObjectId())
    before = database.monitors.find_one()
    response = getattr(client, method)(f"/monitors/{monitor_id}/{action}", data=FORM)
    assert response.status_code == 302
    assert response.headers["Location"] == "/login"
    assert database.monitors.find_one() == before


@pytest.mark.parametrize("method", ["get", "post"])
def test_new_monitor_needs_a_login(client, database, method):
    """Logged-out visitors cannot open or send the new monitor form."""
    response = getattr(client, method)("/monitors/new", data=FORM)
    assert response.headers["Location"] == "/login"
    assert database.monitors.count_documents({}) == 0


@pytest.mark.parametrize("method, action", MONITOR_ROUTES)
def test_other_users_monitor_is_404(client, database, login, method, action):
    """Another user's monitor is not found and stays unchanged."""
    login(client, database)
    monitor_id = add_monitor(database, ObjectId())
    before = database.monitors.find_one()
    response = getattr(client, method)(f"/monitors/{monitor_id}/{action}", data=FORM)
    assert response.status_code == 404
    assert database.monitors.find_one() == before


@pytest.mark.parametrize("method, action", MONITOR_ROUTES)
def test_malformed_id_is_404(client, database, login, method, action):
    """A malformed monitor id is not found."""
    login(client, database)
    response = getattr(client, method)(f"/monitors/not-an-id/{action}", data=FORM)
    assert response.status_code == 404


@pytest.mark.parametrize("action", ["pause", "delete"])
def test_pause_and_delete_refuse_get(client, database, login, action):
    """Opening a pause or delete address as a page changes nothing."""
    monitor_id = add_monitor(database, login(client, database))
    before = database.monitors.find_one()
    assert client.get(f"/monitors/{monitor_id}/{action}").status_code == 405
    assert database.monitors.find_one() == before


def test_new_form_defaults(client, database, login):
    """The empty form suggests 5 minutes and status 200, with no edit actions."""
    login(client, database)
    page = client.get("/monitors/new").get_data(as_text=True)
    assert "<h1>Add monitor</h1>" in page
    assert re.findall(r'<option value="(\d+)" selected>', page) == ["300"]
    assert 'name="expected_status" inputmode="numeric" value="200"' in page
    assert 'id="name" name="name" value=""' in page
    assert "/delete" not in page
    assert "/pause" not in page


def test_create_stores_monitor(client, database, login):
    """A valid form stores the monitor, due now, and opens its page."""
    user_id = login(client, database)
    response = client.post("/monitors/new", data=FORM)
    monitor = database.monitors.find_one()
    assert response.status_code == 302
    assert response.headers["Location"] == f"/monitors/{monitor.pop('_id')}"
    assert monitor == {
        "owner_id": ObjectId(user_id),
        "name": "Example",
        "url": "https://example.com",
        "interval_seconds": 60,
        "expected_status": 204,
        "paused": False,
        "next_check_at": NOW,
        "consecutive_failures": 0,
        "created_at": NOW,
    }
    page = client.get(response.headers["Location"]).get_data(as_text=True)
    assert "Added Example." in page


@pytest.mark.parametrize(
    "case",
    [
        ("name", "", "Name is required."),
        ("url", "ftp://example.com", "URL must start with http:// or https://."),
        (
            "interval_seconds",
            "7",
            "Interval must be 5 or 10 seconds, or 1, 5 or 15 minutes.",
        ),
        ("expected_status", "999", "Expected status must be from 100 to 599."),
    ],
)
def test_create_shows_field_error(client, database, login, case):
    """An invalid field shows only its own error and stores nothing."""
    field, value, message = case
    login(client, database)
    response = client.post("/monitors/new", data={**FORM, field: value})
    page = response.get_data(as_text=True)
    assert response.status_code == 400
    assert {name: error_for(page, name) for name in FORM} == {
        **dict.fromkeys(FORM),
        field: message,
    }
    assert database.monitors.count_documents({}) == 0


def test_invalid_form_keeps_typed_values(client, database, login):
    """After an error the form shows what was typed, safely escaped."""
    login(client, database)
    form = {**FORM, "name": '"><b>x', "expected_status": "abc"}
    page = client.post("/monitors/new", data=form).get_data(as_text=True)
    assert 'value="&#34;&gt;&lt;b&gt;x"' in page
    assert 'value="https://example.com"' in page
    assert 'value="abc"' in page
    assert re.findall(r'<option value="(\d+)" selected>', page) == ["60"]


def test_create_refuses_sixth_monitor(client, database, login):
    """A user with five monitors gets a message instead of a sixth."""
    user_id = login(client, database)
    for _ in range(5):
        add_monitor(database, user_id)
    response = client.post("/monitors/new", data=FORM)
    page = response.get_data(as_text=True)
    assert response.status_code == 400
    assert error_for(page, "limit") == "You can have at most 5 monitors."
    assert 'value="https://example.com"' in page
    assert database.monitors.count_documents({}) == 5


def test_edit_form_is_filled_in(client, database, login):
    """The edit form shows the stored values and the pause and delete forms."""
    monitor_id = add_monitor(database, login(client, database))
    page = client.get(f"/monitors/{monitor_id}/edit").get_data(as_text=True)
    assert "<h1>Edit monitor</h1>" in page
    assert 'value="Old name"' in page
    assert 'value="https://old.example.com"' in page
    assert 'value="301"' in page
    assert re.findall(r'<option value="(\d+)" selected>', page) == ["900"]
    assert f'action="/monitors/{monitor_id}/pause"' in page
    assert (
        f'action="/monitors/{monitor_id}/delete" class="card"'
        ' data-confirm="Delete this monitor?"' in page
    )


@pytest.mark.parametrize("paused, label", [(False, "Pause"), (True, "Resume")])
def test_edit_page_pause_label(client, database, login, paused, label):
    """The pause button says what pressing it will do."""
    monitor_id = add_monitor(database, login(client, database), paused=paused)
    page = client.get(f"/monitors/{monitor_id}/edit").get_data(as_text=True)
    assert f'<button class="btn btn-secondary" type="submit">{label}</button>' in page


def test_edit_saves_only_form_fields(client, database, login):
    """Saving changes the form fields and keeps the schedule and counters."""
    monitor_id = add_monitor(database, login(client, database))
    before = database.monitors.find_one()
    response = client.post(f"/monitors/{monitor_id}/edit", data=FORM)
    assert response.status_code == 302
    assert response.headers["Location"] == f"/monitors/{monitor_id}"
    assert database.monitors.find_one() == {
        **before,
        "name": "Example",
        "url": "https://example.com",
        "interval_seconds": 60,
        "expected_status": 204,
        "next_check_at": NOW + timedelta(seconds=60),
    }


@pytest.mark.parametrize("interval", [5, 10])
def test_edit_to_a_fast_interval_is_due_soon(client, database, login, interval):
    """A slow monitor edited to 5 or 10 seconds is checked one interval later."""
    monitor_id = add_monitor(database, login(client, database), next_check_at=LATER)
    client.post(
        f"/monitors/{monitor_id}/edit", data={**FORM, "interval_seconds": interval}
    )
    monitor = database.monitors.find_one()
    assert monitor["interval_seconds"] == interval
    assert monitor["next_check_at"] == NOW + timedelta(seconds=interval)


def test_edit_invalid_saves_nothing(client, database, login):
    """An invalid edit shows the error and typed values, and saves nothing."""
    monitor_id = add_monitor(database, login(client, database))
    before = database.monitors.find_one()
    response = client.post(f"/monitors/{monitor_id}/edit", data={**FORM, "url": "nope"})
    page = response.get_data(as_text=True)
    assert response.status_code == 400
    assert error_for(page, "url") == "URL must start with http:// or https://."
    assert 'value="nope"' in page
    assert f'action="/monitors/{monitor_id}/delete"' in page
    assert database.monitors.find_one() == before


def test_pause_then_resume(client, database, login):
    """Pausing keeps the schedule; resuming makes the monitor due now."""
    monitor_id = add_monitor(database, login(client, database))
    response = client.post(f"/monitors/{monitor_id}/pause")
    assert response.headers["Location"] == f"/monitors/{monitor_id}"
    paused = database.monitors.find_one()
    assert (paused["paused"], paused["next_check_at"]) == (True, LATER)
    page = client.post(f"/monitors/{monitor_id}/pause", follow_redirects=True)
    resumed = database.monitors.find_one()
    assert (resumed["paused"], resumed["next_check_at"]) == (False, NOW)
    assert "Paused Old name." in page.get_data(as_text=True)
    assert "Resumed Old name." in page.get_data(as_text=True)


def test_delete_removes_only_that_monitor(client, database, login):
    """Deleting removes the monitor's own history and nothing else."""
    user_id = login(client, database)
    monitor_id = add_monitor(database, user_id)
    other_id = add_monitor(database, user_id)
    for target in (monitor_id, other_id):
        database.checks.insert_one({"monitor_id": target})
        database.incidents.insert_one({"monitor_id": target})
    response = client.post(f"/monitors/{monitor_id}/delete")
    assert response.status_code == 302
    assert response.headers["Location"] == "/dashboard"
    assert database.monitors.distinct("_id") == [other_id]
    assert database.checks.distinct("monitor_id") == [other_id]
    assert database.incidents.distinct("monitor_id") == [other_id]


@pytest.mark.parametrize(
    "case",
    [
        ("edit", "update_monitor", False),
        ("pause", "toggle_pause", None),
        ("delete", "delete_monitor", False),
    ],
)
def test_monitor_gone_before_write_is_404(client, database, login, monkeypatch, case):
    """A monitor deleted between the ownership check and the write is a 404."""
    action, function, result = case
    monitor_id = add_monitor(database, login(client, database))
    monkeypatch.setattr(monitor_store, function, lambda *args: result)
    response = client.post(f"/monitors/{monitor_id}/{action}", data=FORM)
    assert response.status_code == 404


def test_new_form_lists_every_interval_with_a_label(client, database, login):
    """The interval menu offers 5 and 10 seconds and the minute choices."""
    login(client, database)
    page = client.get("/monitors/new").get_data(as_text=True)
    labels = re.findall(r'<option value="\d+"[^>]*>([^<]+)</option>', page)
    assert labels == ["5 seconds", "10 seconds", "1 minute", "5 minutes", "15 minutes"]
    assert "Use 5 or 10 seconds only for sites you run yourself." in page


@pytest.mark.parametrize("interval", ["5", "10"])
def test_fast_intervals_can_be_saved(client, database, login, interval):
    """A monitor can be created with a 5 or 10 second interval."""
    login(client, database)
    client.post("/monitors/new", data={**FORM, "interval_seconds": interval})
    assert database.monitors.find_one()["interval_seconds"] == int(interval)
