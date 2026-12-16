"""Tests for the chart data endpoint and the monitor detail page."""

from datetime import datetime, timedelta

import pytest
from bson import ObjectId

from app import common

NOW = datetime(2026, 12, 15, 12, 0, 0)


@pytest.fixture(autouse=True)
def fixed_now(monkeypatch):
    """Make utcnow return a known time."""
    monkeypatch.setattr(common, "utcnow", lambda: NOW)


def add_monitor(database, owner_id, **fields):
    """Insert a monitor owned by the user id string and return its id."""
    document = {
        "owner_id": ObjectId(owner_id),
        "name": "Example",
        "url": "https://example.com",
        "paused": False,
    }
    document.update(fields)
    return database.monitors.insert_one(document).inserted_id


def add_check(database, monitor_id, ago, ok=True, response_ms=100, **fields):
    """Insert a check made the given timedelta before NOW."""
    document = {
        "monitor_id": monitor_id,
        "ok": ok,
        "status_code": 200 if ok else 503,
        "response_ms": response_ms if ok else None,
        "error": None if ok else "Expected 200, got 503",
        "checked_at": NOW - ago,
    }
    document.update(fields)
    database.checks.insert_one(document)


def add_incident(database, monitor_id, started_ago, ended_ago=None, error="boom"):
    """Insert an incident; ended_ago None leaves it open."""
    database.incidents.insert_one(
        {
            "monitor_id": monitor_id,
            "started_at": NOW - started_ago,
            "ended_at": None if ended_ago is None else NOW - ended_ago,
            "last_error": error,
        }
    )


def logged_in_monitor(client, database, login, **fields):
    """Log in a user and give them a monitor; return its id."""
    return add_monitor(database, login(client, database), **fields)


def test_checks_json_shape_and_order(client, database, login):
    """Checks come back oldest first with Z times in whole seconds."""
    monitor_id = logged_in_monitor(client, database, login)
    add_check(database, monitor_id, timedelta(minutes=5), response_ms=120)
    add_check(
        database,
        monitor_id,
        timedelta(minutes=30, microseconds=-345000),
        ok=False,
    )
    response = client.get(f"/api/monitors/{monitor_id}/checks?hours=1")
    assert response.status_code == 200
    assert response.get_json() == {
        "checks": [
            {"t": "2026-12-15T11:30:00Z", "ok": False, "ms": None},
            {"t": "2026-12-15T11:55:00Z", "ok": True, "ms": 120},
        ]
    }


@pytest.mark.parametrize(
    "case",
    [
        ("1", timedelta(minutes=59), timedelta(minutes=61)),
        ("24", timedelta(hours=23), timedelta(hours=25)),
        ("168", timedelta(days=6, hours=23), timedelta(days=7, hours=1)),
    ],
)
def test_checks_window(client, database, login, case):
    """Only checks inside the chosen window are returned."""
    hours, inside, outside = case
    monitor_id = logged_in_monitor(client, database, login)
    add_check(database, monitor_id, inside, response_ms=1)
    add_check(database, monitor_id, outside, response_ms=2)
    response = client.get(f"/api/monitors/{monitor_id}/checks?hours={hours}")
    assert [check["ms"] for check in response.get_json()["checks"]] == [1]


def test_checks_window_includes_exact_start(client, database, login):
    """A check exactly at the start of the window is included."""
    monitor_id = logged_in_monitor(client, database, login)
    add_check(database, monitor_id, timedelta(hours=1))
    response = client.get(f"/api/monitors/{monitor_id}/checks?hours=1")
    assert len(response.get_json()["checks"]) == 1


def test_checks_default_to_24_hours(client, database, login):
    """With no hours value the window is 24 hours."""
    monitor_id = logged_in_monitor(client, database, login)
    add_check(database, monitor_id, timedelta(hours=2), response_ms=1)
    add_check(database, monitor_id, timedelta(hours=23), response_ms=2)
    add_check(database, monitor_id, timedelta(hours=25), response_ms=3)
    response = client.get(f"/api/monitors/{monitor_id}/checks")
    assert [check["ms"] for check in response.get_json()["checks"]] == [2, 1]


@pytest.mark.parametrize("hours", ["2", "0", "abc", "", "-1", "24.0", " 24"])
def test_checks_bad_hours(client, database, login, hours):
    """Any hours value other than 1, 24 or 168 is a 400."""
    monitor_id = logged_in_monitor(client, database, login)
    response = client.get(
        f"/api/monitors/{monitor_id}/checks", query_string={"hours": hours}
    )
    assert response.status_code == 400


def test_checks_only_for_that_monitor(client, database, login):
    """Checks of the user's other monitors are not included."""
    user_id = login(client, database)
    monitor_id = add_monitor(database, user_id)
    other_id = add_monitor(database, user_id, name="Other")
    add_check(database, monitor_id, timedelta(minutes=1), response_ms=1)
    add_check(database, other_id, timedelta(minutes=1), response_ms=2)
    response = client.get(f"/api/monitors/{monitor_id}/checks")
    assert [check["ms"] for check in response.get_json()["checks"]] == [1]


def test_checks_other_users_monitor_is_404(client, database, login):
    """Another user's monitor is not found, even with a bad hours value."""
    other_user = database.users.insert_one({"username": "other"}).inserted_id
    monitor_id = add_monitor(database, str(other_user))
    login(client, database)
    assert client.get(f"/api/monitors/{monitor_id}/checks").status_code == 404
    response = client.get(f"/api/monitors/{monitor_id}/checks?hours=5")
    assert response.status_code == 404


def test_checks_malformed_id_is_404(client, database, login):
    """A malformed monitor id is not found."""
    login(client, database)
    assert client.get("/api/monitors/not-an-id/checks").status_code == 404


def test_checks_require_login(client, database):
    """Logged-out requests are sent to the login page."""
    monitor_id = add_monitor(database, str(ObjectId()))
    response = client.get(f"/api/monitors/{monitor_id}/checks")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_detail_header(client, database, login):
    """The detail page shows the name, URL, status and chart placeholder."""
    monitor_id = logged_in_monitor(
        client, database, login, name="My <site>", url="https://example.org/x"
    )
    add_check(database, monitor_id, timedelta(minutes=1))
    page = client.get(f"/monitors/{monitor_id}").get_data(as_text=True)
    assert "My &lt;site&gt;" in page
    assert 'href="https://example.org/x"' in page
    assert '<span class="badge up">up</span>' in page
    assert f'id="response-chart" data-monitor-id="{monitor_id}"' in page


@pytest.mark.parametrize(
    "case",
    [
        (False, [], False, "pending"),
        (False, [True], False, "up"),
        (False, [False], False, "warning"),
        (False, [True], True, "down"),
        (True, [False], True, "paused"),
    ],
)
def test_detail_status(client, database, login, case):
    """The badge uses the status from the latest check and open incident."""
    paused, checks, incident, status = case
    monitor_id = logged_in_monitor(client, database, login, paused=paused)
    for index, ok in enumerate(checks):
        add_check(database, monitor_id, timedelta(minutes=index + 1), ok=ok)
    if incident:
        add_incident(database, monitor_id, timedelta(minutes=10))
    page = client.get(f"/monitors/{monitor_id}").get_data(as_text=True)
    assert f'<span class="badge {status}">{status}</span>' in page


def test_detail_status_uses_latest_check(client, database, login):
    """An older failure does not hide a newer success."""
    monitor_id = logged_in_monitor(client, database, login)
    add_check(database, monitor_id, timedelta(minutes=2), ok=False)
    add_check(database, monitor_id, timedelta(minutes=1), ok=True)
    page = client.get(f"/monitors/{monitor_id}").get_data(as_text=True)
    assert '<span class="badge up">up</span>' in page


def test_detail_numbers(client, database, login):
    """Uptime uses 24 h and 7 d windows; the average uses 24 h and skips failures."""
    monitor_id = logged_in_monitor(client, database, login)
    add_check(database, monitor_id, timedelta(hours=1), response_ms=100)
    add_check(database, monitor_id, timedelta(hours=2), response_ms=201)
    add_check(database, monitor_id, timedelta(hours=3), ok=False)
    add_check(database, monitor_id, timedelta(days=2), response_ms=1000)
    add_check(database, monitor_id, timedelta(days=3), ok=False)
    add_check(database, monitor_id, timedelta(days=8), response_ms=5000)
    page = client.get(f"/monitors/{monitor_id}").get_data(as_text=True)
    assert '<strong id="uptime-1h">100.0%</strong>' in page
    assert '<strong id="uptime-24h">66.7%</strong>' in page
    assert '<strong id="uptime-7d">60.0%</strong>' in page
    assert '<strong id="average-response">151 ms</strong>' in page


def test_detail_numbers_without_checks(client, database, login):
    """With no checks the numbers show a dash."""
    monitor_id = logged_in_monitor(client, database, login)
    page = client.get(f"/monitors/{monitor_id}").get_data(as_text=True)
    assert '<strong id="uptime-1h">–</strong>' in page
    assert '<strong id="uptime-24h">–</strong>' in page
    assert '<strong id="uptime-7d">–</strong>' in page
    assert '<strong id="average-response">–</strong>' in page
    assert "No checks yet." in page
    assert "No incidents." in page


def test_detail_lists_last_20_checks_newest_first(client, database, login):
    """Only the 20 newest checks are listed, newest first."""
    monitor_id = logged_in_monitor(client, database, login)
    for minute in range(1, 26):
        add_check(database, monitor_id, timedelta(minutes=minute))
    page = client.get(f"/monitors/{monitor_id}").get_data(as_text=True)
    table = page.split('id="recent-checks"')[1].split("</table>")[0]
    assert table.count("<tr>") == 21
    assert "2026-12-15 11:59:00 UTC" in table
    assert "2026-12-15 11:40:00 UTC" in table
    assert "2026-12-15 11:39:00 UTC" not in table
    assert table.index("11:59:00") < table.index("11:40:00")


def test_detail_check_row(client, database, login):
    """A failed check shows its status code, error and a dash for the time."""
    monitor_id = logged_in_monitor(client, database, login)
    add_check(database, monitor_id, timedelta(minutes=1), ok=False)
    page = client.get(f"/monitors/{monitor_id}").get_data(as_text=True)
    table = page.split('id="recent-checks"')[1].split("</table>")[0]
    assert '<span class="badge down">failed</span>' in table
    assert "<td>503</td>" in table
    assert "<td>–</td>" in table
    assert "Expected 200, got 503" in table


def test_detail_incidents(client, database, login):
    """Incidents are listed newest first with durations; open ones say ongoing."""
    monitor_id = logged_in_monitor(client, database, login)
    add_incident(
        database,
        monitor_id,
        timedelta(hours=6),
        timedelta(hours=5, minutes=40),
        error="old error",
    )
    add_incident(database, monitor_id, timedelta(minutes=4, seconds=12), error="now")
    page = client.get(f"/monitors/{monitor_id}").get_data(as_text=True)
    table = page.split('id="incidents"')[1].split("</table>")[0]
    assert table.count("<tr>") == 3
    assert "<td>ongoing</td>" in table
    assert "<td>4m 12s</td>" in table
    assert "<td>20m</td>" in table
    assert "2026-12-15 06:20:00 UTC" in table
    assert table.index("4m 12s") < table.index("20m")
    assert table.index("now") < table.index("old error")


def test_detail_ignores_other_monitors(client, database, login):
    """Checks and incidents of another monitor are not shown."""
    user_id = login(client, database)
    monitor_id = add_monitor(database, user_id)
    other_id = add_monitor(database, user_id, name="Other")
    add_check(database, other_id, timedelta(minutes=1))
    add_incident(database, other_id, timedelta(minutes=5))
    page = client.get(f"/monitors/{monitor_id}").get_data(as_text=True)
    assert "No checks yet." in page
    assert "No incidents." in page
    assert '<span class="badge pending">pending</span>' in page


def test_detail_other_users_monitor_is_404(client, database, login):
    """Another user's monitor is not found."""
    other_user = database.users.insert_one({"username": "other"}).inserted_id
    monitor_id = add_monitor(database, str(other_user))
    login(client, database)
    assert client.get(f"/monitors/{monitor_id}").status_code == 404


def test_detail_malformed_id_is_404(client, database, login):
    """A malformed monitor id is not found."""
    login(client, database)
    assert client.get("/monitors/not-an-id").status_code == 404


def test_detail_requires_login(client, database):
    """Logged-out visitors are sent to the login page."""
    monitor_id = add_monitor(database, str(ObjectId()))
    response = client.get(f"/monitors/{monitor_id}")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_detail_section_headings_and_incident_note(client, database, login):
    """The checks heading has no fixed count and the incident note is shown."""
    monitor_id = logged_in_monitor(client, database, login)
    add_check(database, monitor_id, timedelta(minutes=1))
    page = client.get(f"/monitors/{monitor_id}").get_data(as_text=True)
    assert "<h2>Recent checks</h2>" in page
    assert "Last 20" not in page
    assert 'class="muted" id="incident-note">An outage starts after 3 failed' in page


@pytest.mark.parametrize(
    "url",
    ["http://example.com", "https://example.com/a?b=1", "HTTPS://EXAMPLE.COM"],
)
def test_detail_links_web_urls(client, database, login, url):
    """An http or https URL is shown as a link."""
    monitor_id = logged_in_monitor(client, database, login, url=url)
    page = client.get(f"/monitors/{monitor_id}").get_data(as_text=True)
    assert '<p id="monitor-url"><a href="' in page
    assert 'rel="noopener noreferrer"' in page


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "JavaScript:alert(1)",
        " javascript:alert(1)",
        "data:text/html,<script>alert(1)</script>",
        "ftp://example.com",
        "http:/example.com",
        "",
    ],
)
def test_detail_does_not_link_other_urls(client, database, login, url):
    """Any other URL is shown as escaped plain text, never as a link."""
    monitor_id = logged_in_monitor(client, database, login, url=url)
    page = client.get(f"/monitors/{monitor_id}").get_data(as_text=True)
    section = page.split('<p id="monitor-url">')[1].split("</p>")[0]
    assert "<a" not in section
    assert "<script>" not in page.split("<main")[1]


def test_detail_without_url_is_plain_text(client, database, login):
    """A monitor with no url field still renders without a link."""
    user_id = login(client, database)
    monitor_id = database.monitors.insert_one(
        {"owner_id": ObjectId(user_id), "name": "No url", "paused": False}
    ).inserted_id
    response = client.get(f"/monitors/{monitor_id}")
    assert response.status_code == 200
    section = response.get_data(as_text=True).split('<p id="monitor-url">')[1]
    assert "<a" not in section.split("</p>")[0]


CHART_CDN = (
    '<script src="https://cdn.jsdelivr.net/npm/chart.js@4.6.3/dist/chart.umd.min.js"'
    ' integrity="sha384-'
)


def test_detail_chart_markup(client, database, login):
    """The detail page has the chart canvas, range buttons and script tags."""
    monitor_id = logged_in_monitor(client, database, login)
    page = client.get(f"/monitors/{monitor_id}").get_data(as_text=True)
    chart = page.split('id="response-chart"')[1].split("</section>")[0]
    assert '<canvas id="response-canvas"' in chart
    assert 'data-hours="1" aria-pressed="false">1h</button>' in chart
    assert 'data-hours="24" aria-pressed="true">24h</button>' in chart
    assert 'data-hours="168" aria-pressed="false">7d</button>' in chart
    assert chart.count("<button") == 3
    assert CHART_CDN in page
    assert 'crossorigin="anonymous" defer></script>' in page
    assert '<script src="/static/chart.js" defer></script>' in page
    assert page.index(CHART_CDN) < page.index('src="/static/chart.js"')


def test_detail_chart_message_starts_hidden(client, database, login):
    """The chart message element exists and starts hidden and empty."""
    monitor_id = logged_in_monitor(client, database, login)
    page = client.get(f"/monitors/{monitor_id}").get_data(as_text=True)
    assert '<p id="chart-message" hidden></p>' in page


def test_chart_script_is_served(client):
    """The chart script is served and reads the monitor id and checks API."""
    response = client.get("/static/chart.js")
    assert response.status_code == 200
    script = response.get_data(as_text=True)
    response.close()
    assert '"data-monitor-id"' in script
    assert '"/checks?hours="' in script
    assert "No checks in this window" in script


def test_chart_scripts_only_on_detail_page(client):
    """Other pages do not load Chart.js or the chart script."""
    page = client.get("/login").get_data(as_text=True)
    assert "chart.umd.min.js" not in page
    assert "/static/chart.js" not in page


def test_detail_has_a_back_link_and_grid_sections(client, database, login):
    """The page links back to the dashboard and lays its cards out in a grid."""
    monitor_id = logged_in_monitor(client, database, login)
    page = client.get(f"/monitors/{monitor_id}").get_data(as_text=True)
    assert 'id="back-link" href="/dashboard"' in page
    assert page.index('id="back-link"') < page.index("<h1>")
    assert page.count('<div class="detail-grid">') == 1
    for name in ("header", "stats", "chart", "checks", "incidents"):
        assert f"detail-{name}" in page


def test_detail_uptime_for_the_last_hour(client, database, login):
    """The 1 h uptime counts only checks in the last hour, including exactly 1 h."""
    monitor_id = logged_in_monitor(client, database, login)
    add_check(database, monitor_id, timedelta(minutes=5))
    add_check(database, monitor_id, timedelta(minutes=30), ok=False)
    add_check(database, monitor_id, timedelta(hours=1))
    add_check(database, monitor_id, timedelta(hours=1, seconds=1), ok=False)
    add_check(database, monitor_id, timedelta(hours=5), ok=False)
    page = client.get(f"/monitors/{monitor_id}").get_data(as_text=True)
    assert '<strong id="uptime-1h">66.7%</strong>' in page
    assert '<strong id="uptime-24h">40.0%</strong>' in page


def test_chart_script_remembers_the_range(client):
    """The chart script stores the chosen range and only accepts the three ranges."""
    script = client.get("/static/chart.js").get_data(as_text=True)
    assert '"pulsecheck-chart-hours"' in script
    assert "[1, 24, 168]" in script
    assert "window.localStorage" in script
    assert "catch (error)" in script
