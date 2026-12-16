"""Tests for the flaky demo page that flips on a timer."""

from datetime import datetime, timedelta

import pytest

from app import common, demo

START = datetime(2026, 12, 16, 12, 0, 0)


def at(seconds):
    """Return the time the given number of seconds after a cycle start."""
    return START + timedelta(seconds=seconds)


@pytest.fixture(name="clock")
def clock_fixture(monkeypatch):
    """Return set(seconds) that moves the page's clock inside the cycle."""

    def set_time(seconds):
        monkeypatch.setattr(common, "utcnow", lambda: at(seconds))

    return set_time


def badge(response):
    """Return the page's state badge text, or None if it is missing."""
    html = response.get_data(as_text=True)
    for state in ("up", "down"):
        if f'id="demo-state">{state}</span>' in html:
            return state
    return None


def test_cycle_starts_on_a_multiple_of_the_cycle():
    """The test clock starts exactly at the beginning of a cycle."""
    assert int(START.timestamp()) % demo.CYCLE_SECONDS == 0


@pytest.mark.parametrize(
    "seconds, up, left",
    [
        (0, True, 60),
        (1, True, 59),
        (59, True, 1),
        (60, False, 60),
        (61, False, 59),
        (119, False, 1),
        (120, True, 60),
        (180, False, 60),
    ],
)
def test_phase_follows_the_clock(seconds, up, left):
    """The page is up for 60 seconds, down for 60, and repeats."""
    assert demo.phase(at(seconds)) == (up, left)


@pytest.mark.parametrize(
    "seconds, status, state",
    [(0, 200, "up"), (59, 200, "up"), (60, 503, "down"), (119, 503, "down")],
)
def test_page_status_matches_the_phase(client, clock, seconds, status, state):
    """The page returns 200 when up and 503 when down, with a matching badge."""
    clock(seconds)
    response = client.get("/demo/flaky")
    assert response.status_code == status
    assert badge(response) == state


def test_page_shows_the_countdown(client, clock):
    """The page gives the seconds left in the phase and loads the countdown script."""
    clock(45)
    html = client.get("/demo/flaky").get_data(as_text=True)
    assert 'id="demo-countdown" data-seconds="15"' in html
    assert "Switches in 15 seconds." in html
    assert "every 60 seconds" in html
    assert "/static/demo-countdown.js" in html


def test_page_is_not_cached(client, clock):
    """The demo page tells browsers not to store it."""
    clock(0)
    assert client.get("/demo/flaky").headers["Cache-Control"] == "no-store"


def test_everyone_sees_the_same_state(client, database, login, clock):
    """A logged-in user sees the same page as a visitor, with no buttons."""
    clock(60)
    visitor = client.get("/demo/flaky").get_data(as_text=True)
    login(client, database)
    member = client.get("/demo/flaky").get_data(as_text=True)
    assert badge_html(visitor) == badge_html(member) == "down"
    assert 'id="demo-toggle"' not in member
    assert "Take it down" not in member
    assert "Bring it back up" not in member


def badge_html(html):
    """Return the state badge text found in page html."""
    return "down" if 'id="demo-state">down</span>' in html else "up"


def test_toggle_route_is_gone(client, database, login):
    """The old toggle route no longer exists and nothing is stored."""
    login(client, database)
    assert client.post("/demo/flaky/toggle", data={"state": "down"}).status_code == 404
    assert database.demo_state.count_documents({}) == 0


def test_countdown_script_only_on_demo_page(client, clock):
    """Only the demo page loads the countdown script."""
    clock(0)
    assert "/static/demo-countdown.js" not in client.get("/login").get_data(
        as_text=True
    )


def test_countdown_script_is_served(client):
    """The script counts down, reloads at zero and avoids innerHTML."""
    script = client.get("/static/demo-countdown.js").get_data(as_text=True)
    assert "location.reload" in script
    assert "pageshow" in script
    assert "Switches in" in script
    assert "innerHTML" not in script


def test_old_throttle_script_is_gone(client):
    """The throttle script from the toggle is no longer served."""
    assert client.get("/static/throttle.js").status_code == 404
