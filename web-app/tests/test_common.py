"""Tests for the shared helpers."""

from datetime import datetime, timezone
from unittest.mock import patch

import pytest
from bson import ObjectId
from flask import flash, render_template_string, session

from app import common


@pytest.fixture(autouse=True)
def test_routes(app):
    """Add small routes that exercise the helpers."""

    @app.get("/protected", endpoint="protected")
    @common.login_required
    def protected():
        return "secret page"

    @app.get("/monitor/<monitor_id>", endpoint="monitor")
    def monitor(monitor_id):
        return common.owned_monitor_or_404(monitor_id)["name"]

    @app.get("/page", endpoint="page")
    def page():
        return render_template_string(
            '{% extends "base.html" %}{% block title %}Hi{% endblock %}'
            "{% block content %}body text{% endblock %}"
            "{% block scripts %}<script>1</script>{% endblock %}"
        )

    @app.get("/flash", endpoint="flash")
    def flash_route():
        flash("Saved it", "success")
        return render_template_string('{% extends "base.html" %}')


def add_monitor(database, owner_id, name="site"):
    """Insert a monitor and return its id as a string."""
    result = database.monitors.insert_one(
        {"owner_id": ObjectId(owner_id), "name": name}
    )
    return str(result.inserted_id)


def test_get_database_returns_the_configured_database(app, database):
    """get_database reads the app config."""
    with app.app_context():
        assert common.get_database() is database


def test_utcnow_is_naive_utc(monkeypatch):
    """utcnow returns the UTC time without a timezone, like Mongo does."""

    class FixedDatetime(datetime):
        """A datetime whose now() is a known aware UTC time."""

        @classmethod
        def now(cls, tz=None):
            """Return a fixed time in the requested zone."""
            return datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc).astimezone(tz)

    monkeypatch.setattr(common, "datetime", FixedDatetime)

    assert common.utcnow() == datetime(2026, 1, 1, 12, 0)
    assert common.utcnow().tzinfo is None


@pytest.mark.parametrize("value", [None, "bad", "", 123])
def test_parse_object_id_rejects_bad_values(value):
    """None, malformed strings and wrong types give None."""
    assert common.parse_object_id(value) is None


def test_parse_object_id_accepts_a_valid_id():
    """A valid id string becomes an ObjectId."""
    object_id = ObjectId()

    assert common.parse_object_id(str(object_id)) == object_id


def test_current_user_is_none_without_a_session(app, database):
    """With no session, current_user is None and the database is not queried."""
    with app.test_request_context(), patch.object(database.users, "find_one") as find:
        assert common.current_user() is None
        find.assert_not_called()


def test_current_user_is_looked_up_once_per_request(app, database):
    """Repeated calls in one request reuse the first lookup."""
    user_id = database.users.insert_one({"username": "sam"}).inserted_id
    with app.test_request_context():
        session["user_id"] = str(user_id)
        with patch.object(
            database.users, "find_one", wraps=database.users.find_one
        ) as find:
            first = common.current_user()
            second = common.current_user()

    assert first["username"] == "sam"
    assert second is first
    assert find.call_count == 1


def test_logged_out_visitor_is_redirected_to_login(client):
    """Without a session a protected page redirects to the login page."""
    response = client.get("/protected")

    assert response.status_code == 302
    assert response.headers["Location"] == "/login"


def test_login_required_lets_a_logged_in_user_through(client, database, login):
    """A logged-in user sees the protected page."""
    login(client, database)

    assert client.get("/protected").data == b"secret page"


@pytest.mark.parametrize("user_id", ["not-an-id", 123, str(ObjectId())])
def test_bad_or_unknown_session_user_is_logged_out(client, user_id):
    """A malformed, wrongly typed or unknown user id counts as logged out."""
    with client.session_transaction() as client_session:
        client_session["user_id"] = user_id

    response = client.get("/protected")

    assert response.status_code == 302
    assert response.headers["Location"] == "/login"


def test_login_required_forwards_arguments_and_keeps_the_name(
    app, client, login, database
):
    """The decorated view receives its URL arguments and keeps its own name."""

    @app.get("/echo/<word>", endpoint="echo")
    @common.login_required
    def echo(word):
        """Return the word."""
        return word

    login(client, database)

    assert echo.__name__ == "echo"
    assert client.get("/echo/hello").data == b"hello"


def test_owned_monitor_is_returned_to_its_owner(client, database, login):
    """The owner can load their monitor."""
    owner_id = login(client, database)
    monitor_id = add_monitor(database, owner_id, "mine")

    assert client.get(f"/monitor/{monitor_id}").data == b"mine"


def test_other_users_monitor_is_404(client, database, login):
    """Someone else's monitor looks like it does not exist."""
    other_id = database.users.insert_one({"username": "other"}).inserted_id
    monitor_id = add_monitor(database, other_id)
    login(client, database)

    assert client.get(f"/monitor/{monitor_id}").status_code == 404


@pytest.mark.parametrize("monitor_id", ["nonsense", str(ObjectId())])
def test_malformed_or_missing_monitor_is_404(client, database, login, monitor_id):
    """A malformed or unknown monitor id gives 404."""
    login(client, database)

    assert client.get(f"/monitor/{monitor_id}").status_code == 404


def test_monitor_is_404_when_logged_out(client, database):
    """A logged-out visitor gets 404 for any monitor."""
    owner_id = database.users.insert_one({"username": "o"}).inserted_id

    assert client.get(f"/monitor/{add_monitor(database, owner_id)}").status_code == 404


def test_base_template_blocks_and_logged_out_nav(client):
    """The page fills the blocks and offers login and register."""
    body = client.get("/page").data.decode()

    assert "<title>Hi</title>" in body
    assert "body text" in body
    assert "<script>1</script>" in body
    assert 'href="/login"' in body
    assert "Log out" not in body


def test_base_template_logged_in_nav(client, database, login):
    """A logged-in user sees the nav, their name and a POST logout form."""
    login(client, database, "sam")

    body = client.get("/page").data.decode()

    assert "Dashboard" in body
    assert "Demo" in body
    assert '<strong class="menu-user">sam</strong>' in body
    assert 'href="/settings"' in body
    assert 'method="post" action="/logout"' in body
    assert "Register" not in body
    assert 'href="/login"' not in body


def test_nav_shows_each_users_own_name(app, database, login):
    """The name in the nav is the logged-in user's, not a fixed one."""
    for username in ("ann", "bob"):
        client = app.test_client()
        login(client, database, username)
        assert (
            f'<strong class="menu-user">{username}</strong>'
            in client.get("/page").data.decode()
        )


def test_user_text_is_escaped(app, database, login):
    """HTML in a username is escaped, not rendered."""
    client = app.test_client()
    login(client, database, "<b>x</b>")

    body = client.get("/page").data.decode()

    assert "&lt;b&gt;x&lt;/b&gt;" in body
    assert "<b>x</b>" not in body


def test_flash_messages_are_shown(client):
    """A flashed message is rendered with its category."""
    body = client.get("/flash").data.decode()

    assert "Saved it" in body
    assert "flash success" in body


def test_flash_messages_are_escaped(app, client):
    """HTML in a flashed message is escaped."""

    @app.get("/flash-html", endpoint="flash_html")
    def flash_html():
        flash("<b>x</b>", "error")
        return render_template_string('{% extends "base.html" %}')

    body = client.get("/flash-html").data.decode()

    assert "&lt;b&gt;x&lt;/b&gt;" in body


def test_no_flash_block_without_messages(client):
    """The flash container is not rendered when there is nothing to show."""
    assert "flashes" not in client.get("/page").data.decode()


def test_session_fingerprint_depends_on_the_password_hash():
    """The fingerprint is 16 characters, stable, and changes with the hash."""
    first = common.session_fingerprint({"password_hash": "hash-one"})

    assert len(first) == 16
    assert first == common.session_fingerprint({"password_hash": "hash-one"})
    assert first != common.session_fingerprint({"password_hash": "hash-two"})


def test_start_session_replaces_the_cached_user(app, database):
    """After start_session in a request, current_user is the new user."""
    old_id = database.users.insert_one({"username": "old"}).inserted_id
    new = {"_id": database.users.insert_one({"username": "new"}).inserted_id}
    with app.test_request_context():
        session["user_id"] = str(old_id)
        assert common.current_user()["username"] == "old"

        common.start_session(new)

        assert common.current_user()["username"] == "new"
