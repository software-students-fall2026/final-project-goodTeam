"""Tests for the flaky demo page and its toggle."""

import pytest

UP = {"state": "up"}
DOWN = {"state": "down"}


def set_state(database, up):
    """Store the demo state document with the given up value."""
    database.demo_state.insert_one({"name": "flaky", "up": up})


def badge(response):
    """Return the page's state badge text, or None if it is missing."""
    html = response.get_data(as_text=True)
    for state in ("up", "down"):
        if f'id="demo-state">{state}</span>' in html:
            return state
    return None


def test_missing_state_counts_as_up(client):
    """Without a state document the page is up and returns 200."""
    response = client.get("/demo/flaky")
    assert response.status_code == 200
    assert badge(response) == "up"


def test_missing_up_field_counts_as_up(client, database):
    """A state document without up is treated as up."""
    database.demo_state.insert_one({"name": "flaky"})
    response = client.get("/demo/flaky")
    assert response.status_code == 200
    assert badge(response) == "up"


@pytest.mark.parametrize("up, status, state", [(True, 200, "up"), (False, 503, "down")])
def test_status_follows_state(client, database, up, status, state):
    """The page returns 200 when up and 503 when down."""
    set_state(database, up)
    response = client.get("/demo/flaky")
    assert response.status_code == status
    assert badge(response) == state


def test_other_state_documents_are_ignored(client, database):
    """Only the document named flaky decides the state."""
    database.demo_state.insert_one({"name": "other", "up": False})
    assert client.get("/demo/flaky").status_code == 200


def test_page_is_public_without_toggle(client, database):
    """A logged-out visitor sees the state but no toggle form."""
    set_state(database, False)
    response = client.get("/demo/flaky")
    html = response.get_data(as_text=True)
    assert response.status_code == 503
    assert 'id="demo-toggle"' not in html
    assert 'href="/login"' in html


@pytest.mark.parametrize(
    "up, label", [(True, "Take it down"), (False, "Bring it back up")]
)
def test_logged_in_sees_toggle(client, database, login, up, label):
    """A logged-in user sees the toggle button for the current state."""
    login(client, database)
    set_state(database, up)
    html = client.get("/demo/flaky").get_data(as_text=True)
    assert 'id="demo-toggle"' in html
    assert 'action="/demo/flaky/toggle"' in html
    assert label in html


def test_toggle_flips_state(client, database, login):
    """Posting down then up sets each state and redirects to the demo page."""
    login(client, database)
    set_state(database, True)
    response = client.post("/demo/flaky/toggle", data=DOWN)
    assert response.status_code == 302
    assert response.headers["Location"] == "/demo/flaky"
    assert database.demo_state.find_one({"name": "flaky"})["up"] is False
    client.post("/demo/flaky/toggle", data=UP)
    assert database.demo_state.find_one({"name": "flaky"})["up"] is True
    assert database.demo_state.count_documents({}) == 1


def test_toggle_creates_missing_state(client, database, login):
    """The first toggle with no document creates it as down."""
    login(client, database)
    client.post("/demo/flaky/toggle", data=DOWN)
    assert database.demo_state.find_one({"name": "flaky"})["up"] is False


def test_toggle_shows_message(client, database, login):
    """After toggling, the demo page shows the new state and a message."""
    login(client, database)
    response = client.post("/demo/flaky/toggle", data=DOWN, follow_redirects=True)
    assert response.status_code == 503
    assert badge(response) == "down"
    assert "Demo page is now down." in response.get_data(as_text=True)


def test_toggle_requires_login(client, database):
    """A logged-out toggle redirects to login and changes nothing."""
    response = client.post("/demo/flaky/toggle", data=DOWN)
    assert response.status_code == 302
    assert response.headers["Location"] == "/login"
    assert database.demo_state.count_documents({}) == 0


def test_toggle_requires_login_keeps_state(client, database):
    """A logged-out toggle leaves an existing state as it was."""
    set_state(database, False)
    client.post("/demo/flaky/toggle", data=UP)
    assert database.demo_state.find_one({"name": "flaky"})["up"] is False


def test_toggle_rejects_get(client, database, login):
    """The toggle only accepts POST."""
    login(client, database)
    assert client.get("/demo/flaky/toggle").status_code == 405


def test_toggle_is_idempotent(client, database, login):
    """Posting the same state twice leaves it unchanged with a matching message."""
    login(client, database)
    set_state(database, True)
    client.post("/demo/flaky/toggle", data=DOWN)
    response = client.post("/demo/flaky/toggle", data=DOWN, follow_redirects=True)
    assert database.demo_state.find_one({"name": "flaky"})["up"] is False
    assert "Demo page is now down." in response.get_data(as_text=True)
    response = client.post("/demo/flaky/toggle", data=UP, follow_redirects=True)
    assert "Demo page is now up." in response.get_data(as_text=True)
    client.post("/demo/flaky/toggle", data=UP)
    assert database.demo_state.find_one({"name": "flaky"})["up"] is True


@pytest.mark.parametrize(
    "data", [{}, {"state": ""}, {"state": "sideways"}, {"state": "UP"}]
)
def test_toggle_rejects_bad_state(client, database, login, data):
    """A missing or unknown state returns 400 and changes nothing."""
    login(client, database)
    set_state(database, True)
    assert client.post("/demo/flaky/toggle", data=data).status_code == 400
    assert database.demo_state.find_one({"name": "flaky"})["up"] is True


@pytest.mark.parametrize("up, wanted", [(True, "down"), (False, "up")])
def test_button_posts_the_opposite_state(client, database, login, up, wanted):
    """The hidden field matches the button that is shown."""
    login(client, database)
    set_state(database, up)
    html = client.get("/demo/flaky").get_data(as_text=True)
    assert f'<input type="hidden" name="state" value="{wanted}">' in html
    assert html.count('name="state"') == 1


def test_demo_page_is_not_cached(client):
    """The demo page tells browsers not to store it."""
    assert client.get("/demo/flaky").headers["Cache-Control"] == "no-store"


def test_throttle_script_only_on_demo_page(client):
    """Only the demo page loads the throttle script."""
    assert "/static/throttle.js" in client.get("/demo/flaky").get_data(as_text=True)
    assert "/static/throttle.js" not in client.get("/login").get_data(as_text=True)


def test_throttle_script_is_served(client):
    """The script is served with a 3000 ms wait and visible feedback."""
    script = client.get("/static/throttle.js").get_data(as_text=True)
    assert "WAIT_MS = 3000" in script
    assert "preventDefault" in script
    assert "Working" in script
    assert "pageshow" in script
    assert "innerHTML" not in script
