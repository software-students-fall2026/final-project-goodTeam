"""Tests for the error pages."""

import pytest
from flask import render_template_string
from pymongo.errors import PyMongoError

from app import common


@pytest.fixture(autouse=True)
def test_routes(app):
    """Add routes that fail in the ways the error pages must handle."""

    @app.get("/boom", endpoint="boom")
    def boom():
        raise RuntimeError("something broke")

    @app.get("/get-only", endpoint="get_only")
    def get_only():
        return "ok"

    @app.get("/monitor/<monitor_id>", endpoint="monitor")
    def monitor(monitor_id):
        return common.owned_monitor_or_404(monitor_id)["name"]


def test_unknown_address_shows_the_friendly_404(client):
    """A missing page gets the styled 404 with the site nav."""
    response = client.get("/no/such/page")
    body = response.data.decode()

    assert response.status_code == 404
    assert "We can't find that page" in body
    assert 'class="error-code">404<' in body
    assert 'href="/login"' in body
    assert 'class="btn" href="/"' in body


def test_hidden_monitor_shows_the_same_404(client, database, login):
    """Someone else's monitor looks exactly like a missing page."""
    other = database.users.insert_one({"username": "other"}).inserted_id
    monitor_id = database.monitors.insert_one(
        {"owner_id": other, "name": "theirs"}
    ).inserted_id
    login(client, database)

    response = client.get(f"/monitor/{monitor_id}")

    assert response.status_code == 404
    assert "We can't find that page" in response.data.decode()
    assert "theirs" not in response.data.decode()


def test_wrong_method_shows_the_friendly_405(client):
    """Opening the logout address with GET explains instead of showing raw text."""
    response = client.get("/logout")
    body = response.data.decode()

    assert response.status_code == 405
    assert "That isn't allowed here" in body
    assert "Method Not Allowed" not in body


def test_crash_shows_the_friendly_500_without_details(client):
    """An unexpected error gives the styled 500 and leaks nothing."""
    response = client.get("/boom")
    body = response.data.decode()

    assert response.status_code == 500
    assert "Something went wrong" in body
    assert 'class="error-code">500<' in body
    assert "something broke" not in body
    assert "Traceback" not in body


def test_500_page_still_renders_when_the_database_is_down(
    client, database, login, monkeypatch
):
    """If the user lookup fails, the error page shows the logged-out nav."""
    login(client, database)

    def fail(*args, **kwargs):
        raise PyMongoError("database is down")

    monkeypatch.setattr(database.users, "find_one", fail)

    response = client.get("/boom")
    body = response.data.decode()

    assert response.status_code == 500
    assert "Something went wrong" in body
    assert 'href="/login"' in body


@pytest.mark.parametrize(
    "method, path, status",
    [("get", "/nope", 404), ("get", "/logout", 405), ("get", "/boom", 500)],
)
def test_every_error_page_uses_the_site_layout(client, method, path, status):
    """404, 405 and 500 pages all extend the base template."""
    response = getattr(client, method)(path)
    body = response.data.decode()

    assert response.status_code == status
    assert "/static/style.css" in body
    assert 'class="site-header"' in body
    assert 'class="btn" href="/"' in body


def test_logged_in_error_page_shows_the_user_nav(client, database, login):
    """A logged-in user keeps their nav, name and logout button on a 404."""
    login(client, database, "sam")

    body = client.get("/nope").data.decode()

    assert '<strong class="menu-user">sam</strong>' in body
    assert 'href="/dashboard"' in body
    assert 'action="/logout"' in body
    assert 'href="/login"' not in body


def test_post_to_a_get_only_address_shows_the_friendly_405(client):
    """A POST to a page that only accepts GET gets the same friendly page."""
    response = client.post("/get-only", data={})

    assert response.status_code == 405
    assert "That isn't allowed here" in response.data.decode()


@pytest.mark.parametrize("case", [("/nope", 404), ("/logout", 405)])
def test_other_error_pages_survive_a_database_outage(
    client, database, login, monkeypatch, case
):
    """The 404 and 405 pages also fall back to the logged-out nav."""
    path, status = case
    login(client, database)

    def fail(*args, **kwargs):
        raise PyMongoError("database is down")

    monkeypatch.setattr(database.users, "find_one", fail)

    response = client.get(path)

    assert response.status_code == status
    assert 'href="/login"' in response.data.decode()


@pytest.mark.parametrize("monitor_id", ["not-an-id", "0" * 24])
def test_bad_monitor_addresses_show_the_404(client, database, login, monitor_id):
    """A malformed or unknown monitor id looks like any missing page."""
    login(client, database)

    response = client.get(f"/monitor/{monitor_id}")

    assert response.status_code == 404
    assert "We can't find that page" in response.data.decode()


def test_logged_out_visitors_get_the_404_for_any_monitor(client):
    """Without a login every monitor address is a 404."""
    response = client.get("/monitor/" + "0" * 24)

    assert response.status_code == 404
    assert 'href="/login"' in response.data.decode()


def render_macro(app, call):
    """Render one call of the field_error macro and return the HTML."""
    with app.test_request_context():
        return render_template_string(
            '{% from "_forms.html" import field_error %}' + call
        ).strip()


def test_field_error_macro_shows_a_message(app):
    """With a message the paragraph is visible, an alert and clears on its field."""
    html = render_macro(app, '{{ field_error("username", "Too short") }}')

    assert html == (
        '<p class="error" id="username-error" data-clear-on="username" '
        'role="alert">Too short</p>'
    )


@pytest.mark.parametrize("message", ["None", '""'])
def test_field_error_macro_is_hidden_without_a_message(app, message):
    """With no message the paragraph is present but hidden."""
    html = render_macro(app, '{{ field_error("username", ' + message + ") }}")

    assert html == (
        '<p class="error" id="username-error" data-clear-on="username" '
        'role="alert" hidden></p>'
    )


def test_field_error_macro_can_clear_on_several_fields(app):
    """A form-level error can name every field that clears it."""
    html = render_macro(app, '{{ field_error("login", "Bad", "username password") }}')

    assert 'id="login-error"' in html
    assert 'data-clear-on="username password"' in html


def test_field_error_macro_escapes_the_message(app):
    """HTML in a message is escaped."""
    html = render_macro(app, '{{ field_error("x", "<b>hi</b>") }}')

    assert "&lt;b&gt;hi&lt;/b&gt;" in html
    assert "<b>" not in html
