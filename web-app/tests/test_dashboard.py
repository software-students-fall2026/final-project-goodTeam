"""Tests for the dashboard that lists a user's monitors."""

import re
from datetime import datetime, timedelta

import pytest
from bson import ObjectId

from app import monitors

NOW = datetime(2026, 12, 15, 12, 0, 0)


@pytest.fixture(autouse=True)
def fixed_now(monkeypatch):
    """Make the dashboard see a known time."""
    monkeypatch.setattr(monitors, "utcnow", lambda: NOW)


def add_monitor(database, owner_id, name="Example", paused=False, age=1):
    """Insert a monitor created the given number of days ago and return its id."""
    return database.monitors.insert_one(
        {
            "owner_id": ObjectId(owner_id),
            "name": name,
            "paused": paused,
            "created_at": NOW - timedelta(days=age),
        }
    ).inserted_id


def add_check(database, monitor_id, ago, ok=True, response_ms=100):
    """Insert a check made the given timedelta before now."""
    database.checks.insert_one(
        {
            "monitor_id": monitor_id,
            "ok": ok,
            "response_ms": response_ms,
            "checked_at": NOW - ago,
        }
    )


def add_incident(database, monitor_id, ended_at=None):
    """Insert an incident that started an hour ago; ended_at None leaves it open."""
    started_at = NOW - timedelta(hours=1)
    database.incidents.insert_one(
        {"monitor_id": monitor_id, "started_at": started_at, "ended_at": ended_at}
    )


def table_rows(client):
    """Return the dashboard's table rows, each as a list of cell texts."""
    response = client.get("/dashboard")
    assert response.status_code == 200
    body = response.get_data(as_text=True).split("<tbody>")[1].split("</tbody>")[0]
    return [
        [
            re.sub(r"<[^>]+>", "", cell).strip()
            for cell in re.findall(r"<td>.*</td>", row)
        ]
        for row in body.split("</tr>")[:-1]
    ]


def test_dashboard_needs_a_login(client):
    """Logged-out visitors are sent to the login page."""
    response = client.get("/dashboard")
    assert response.status_code == 302
    assert response.headers["Location"] == "/login"


def test_dashboard_without_monitors(client, database, login):
    """With no monitors there is a message and an add button but no table."""
    login(client, database)
    page = client.get("/dashboard").get_data(as_text=True)
    assert "You have no monitors yet." in page
    assert '<a class="btn" href="/monitors/new">Add monitor</a>' in page
    assert "<table" not in page


@pytest.mark.parametrize(
    "case",
    [
        (False, [], False, "pending"),
        (False, [True, False], False, "up"),
        (False, [False, True], False, "warning"),
        (False, [False], True, "down"),
        (True, [False], True, "paused"),
    ],
)
def test_dashboard_status(client, database, login, case):
    """Each status is shown, using the newest check and the open incident."""
    paused, newest_first, incident, status = case
    monitor_id = add_monitor(database, login(client, database), paused=paused)
    for index, ok in enumerate(newest_first):
        add_check(database, monitor_id, timedelta(minutes=index + 1), ok)
    if incident:
        add_incident(database, monitor_id)
    page = client.get("/dashboard").get_data(as_text=True)
    assert re.findall(r'<span class="badge (\w+)">(\w+)</span>', page) == [
        (status, status)
    ]


def test_closed_incident_is_not_down(client, database, login):
    """A monitor that recovered is shown as up."""
    monitor_id = add_monitor(database, login(client, database))
    add_check(database, monitor_id, timedelta(minutes=1))
    add_incident(database, monitor_id, ended_at=NOW - timedelta(minutes=30))
    assert table_rows(client)[0][1] == "up"


def test_dashboard_numbers_use_last_24_hours(client, database, login):
    """Older checks do not count, and the average skips failed checks."""
    monitor_id = add_monitor(database, login(client, database))
    add_check(database, monitor_id, timedelta(minutes=5), response_ms=100)
    add_check(database, monitor_id, timedelta(hours=23), response_ms=200)
    add_check(database, monitor_id, timedelta(hours=2), ok=False, response_ms=9000)
    add_check(database, monitor_id, timedelta(hours=25), response_ms=5000)
    assert table_rows(client) == [
        ["Example", "up", "66.7%", "150 ms", "2026-12-15 11:55:00 UTC", "Edit"]
    ]


def test_dashboard_without_checks(client, database, login):
    """A monitor that was never checked shows dashes and Never."""
    add_monitor(database, login(client, database))
    assert table_rows(client) == [["Example", "pending", "–", "–", "Never", "Edit"]]


def test_dashboard_shows_zero_values(client, database, login):
    """Zero uptime and a 0 ms average are numbers, not dashes."""
    user_id = login(client, database)
    failing = add_monitor(database, user_id, "Failing", age=2)
    fast = add_monitor(database, user_id, "Fast", age=1)
    add_check(database, failing, timedelta(minutes=1), ok=False)
    add_check(database, fast, timedelta(minutes=1), response_ms=0)
    rows = table_rows(client)
    assert rows[0][2:4] == ["0.0%", "–"]
    assert rows[1][2:4] == ["100.0%", "0 ms"]


def test_last_checked_can_be_older_than_24_hours(client, database, login):
    """A long-paused monitor still shows when it was last checked."""
    monitor_id = add_monitor(database, login(client, database), paused=True)
    add_check(database, monitor_id, timedelta(days=3))
    assert table_rows(client) == [
        ["Example", "paused", "–", "–", "2026-12-12 12:00:00 UTC", "Edit"]
    ]


def test_each_monitor_shows_its_own_data_oldest_first(client, database, login):
    """Monitors are in creation order and do not mix their checks or incidents."""
    user_id = login(client, database)
    newer = add_monitor(database, user_id, "Newer", age=1)
    older = add_monitor(database, user_id, "Older", age=2)
    add_check(database, newer, timedelta(minutes=1), response_ms=10)
    add_check(database, older, timedelta(minutes=2), ok=False)
    add_incident(database, older)
    assert table_rows(client) == [
        ["Older", "down", "0.0%", "–", "2026-12-15 11:58:00 UTC", "Edit"],
        ["Newer", "up", "100.0%", "10 ms", "2026-12-15 11:59:00 UTC", "Edit"],
    ]


def test_dashboard_lists_only_own_monitors(client, database, login):
    """Another user's monitors are not shown."""
    user_id = login(client, database)
    add_monitor(database, ObjectId(), "Someone else's")
    add_monitor(database, user_id, "Mine")
    assert [row[0] for row in table_rows(client)] == ["Mine"]


def test_dashboard_links_and_escaping(client, database, login):
    """Each row links to the detail and edit pages, and names are escaped."""
    monitor_id = add_monitor(database, login(client, database), "<b>x</b>")
    page = client.get("/dashboard").get_data(as_text=True)
    assert f'<a href="/monitors/{monitor_id}">&lt;b&gt;x&lt;/b&gt;</a>' in page
    assert f'href="/monitors/{monitor_id}/edit"' in page
    assert '<a class="btn" href="/monitors/new">Add monitor</a>' in page
    assert "<b>x</b>" not in page


def test_delete_returns_to_dashboard(client, database, login):
    """Deleting the last monitor shows the message on the empty dashboard."""
    monitor_id = add_monitor(database, login(client, database))
    response = client.post(f"/monitors/{monitor_id}/delete", follow_redirects=True)
    page = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Deleted Example." in page
    assert "You have no monitors yet." in page


@pytest.mark.parametrize("with_monitor", [True, False])
def test_dashboard_has_refresh_markup(client, database, login, with_monitor):
    """The dashboard wraps its content for the refresh script and shows a note."""
    user_id = login(client, database)
    if with_monitor:
        add_monitor(database, user_id)
    page = client.get("/dashboard").get_data(as_text=True)
    assert '<p id="refresh-note" class="muted"></p>' in page
    assert '<div id="dashboard-content">' in page
    assert page.index('id="dashboard-content"') < page.index("Add monitor")
    assert page.index("</div>", page.index("Add monitor")) < page.index(
        "dashboard-refresh.js"
    )
    assert '<script src="/static/dashboard-refresh.js" defer></script>' in page


def test_refresh_script_only_on_dashboard(client, database, login):
    """Other pages do not load the dashboard refresh script."""
    assert "dashboard-refresh.js" not in client.get("/login").get_data(as_text=True)
    user_id = login(client, database)
    monitor_id = add_monitor(database, user_id)
    page = client.get(f"/monitors/{monitor_id}").get_data(as_text=True)
    assert "dashboard-refresh.js" not in page


def test_refresh_script_is_served(client):
    """The script polls the dashboard, keeps the table on failure and avoids innerHTML."""
    response = client.get("/static/dashboard-refresh.js")
    assert response.status_code == 200
    script = response.get_data(as_text=True)
    response.close()
    assert 'fetch("/dashboard"' in script
    assert "REFRESH_MS = 30000" in script
    assert "response.redirected" in script
    assert "document.hidden" in script
    assert "Could not refresh" in script
    assert "innerHTML" not in script
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", script)
