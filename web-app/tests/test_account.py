"""Tests for the account settings page and the session fingerprint."""

import re

import pytest
from werkzeug.security import check_password_hash

from app import account, auth

USERNAME = "sam_01"
PASSWORD = "correct horse"
NEW_PASSWORD = "battery staple"


def sign_up(client, username=USERNAME, password=PASSWORD):
    """Register through the real form so the user has a password and fingerprint."""
    client.post("/register", data={"username": username, "password": password})


def change_username(client, new_username, password=PASSWORD):
    """Post the change-username form."""
    return client.post(
        "/settings/username",
        data={"new_username": new_username, "username_password": password},
    )


def change_password(client, new="battery staple", current=PASSWORD, confirm=None):
    """Post the change-password form; confirm defaults to the new password."""
    return client.post(
        "/settings/password",
        data={
            "current_password": current,
            "new_password": new,
            "confirm_password": new if confirm is None else confirm,
        },
    )


def error_for(body, name):
    """Return the text of the error paragraph above a field, or None if hidden."""
    match = re.search(rf'<p class="error" id="{name}-error"([^>]*)>([^<]*)</p>', body)
    assert match, name
    return None if "hidden" in match.group(1) else match.group(2)


def stored(database, username=USERNAME):
    """Return the stored user document."""
    return database.users.find_one({"username": username})


@pytest.mark.parametrize(
    "method,path",
    [
        ("get", "/settings"),
        ("post", "/settings/username"),
        ("post", "/settings/password"),
    ],
)
def test_settings_needs_a_login(client, method, path):
    """Logged-out visitors are sent to the login page."""
    response = getattr(client, method)(path, data={})

    assert response.status_code == 302
    assert response.headers["Location"] == "/login"


def test_settings_page_shows_both_forms_without_errors(client):
    """The page names the user and offers both forms with all errors hidden."""
    sign_up(client)

    response = client.get("/settings")
    body = response.data.decode()

    assert response.status_code == 200
    assert "<strong>sam_01</strong>" in body
    assert 'action="/settings/username"' in body
    assert 'action="/settings/password"' in body
    for name in (
        "new_username",
        "username_password",
        "current_password",
        "new_password",
        "confirm_password",
    ):
        assert error_for(body, name) is None
    assert 'data-match="new_password"' in body
    assert f'data-min-length="{auth.MIN_PASSWORD_LENGTH}"' in body
    assert body.count('<form method="post" action="/settings/') == 2
    assert body.count("novalidate data-validate>") == 2
    assert '/static/form-errors.js" defer' in body
    assert f'data-pattern="{auth.USERNAME_PATTERN.pattern}"' in body
    assert f'data-message="{auth.USERNAME_ERROR}"' in body
    assert f'data-message="{auth.PASSWORD_ERROR}"' in body
    assert f'data-message="{account.MISMATCH}"' in body
    assert body.count("data-required") == 5
    assert body.count('type="password"') == 4
    assert 'data-clear-on="confirm_password new_password"' in body


def test_username_change_updates_only_the_username(client, database):
    """A correct password changes the name and keeps the password and login."""
    sign_up(client)
    before = stored(database)

    response = change_username(client, "sam_02")

    after = database.users.find_one({"_id": before["_id"]})
    assert response.status_code == 302
    assert response.headers["Location"] == "/settings"
    assert after["username"] == "sam_02"
    assert after["password_hash"] == before["password_hash"]
    assert after["created_at"] == before["created_at"]
    body = client.get("/settings").data.decode()
    assert "Your username is now sam_02." in body
    assert '<strong class="menu-user">sam_02</strong>' in body


def test_username_change_keeps_other_devices_signed_in(app, client):
    """Only a password change signs out other devices."""
    sign_up(client)
    other = app.test_client()
    other.post("/login", data={"username": USERNAME, "password": PASSWORD})

    change_username(client, "sam_02")

    assert other.get("/settings").status_code == 200


def test_username_change_rejects_a_wrong_password(client, database):
    """A wrong password blocks the change and shows the error above its field."""
    sign_up(client)

    response = change_username(client, "sam_02", password="nope nope nope")

    body = response.data.decode()
    assert response.status_code == 400
    assert error_for(body, "username_password") == account.WRONG_PASSWORD
    assert error_for(body, "new_username") is None
    assert 'value="sam_02"' in body
    assert stored(database)["username"] == USERNAME
    assert database.users.find_one({"username": "sam_02"}) is None


@pytest.mark.parametrize(
    "new_username", ["", "ab", "a" * 31, "has space", "bad-dash", "abc\n"]
)
def test_username_change_rejects_invalid_names(client, database, new_username):
    """Names that fail the registration rule are refused."""
    sign_up(client)

    response = change_username(client, new_username)

    assert response.status_code == 400
    assert error_for(response.data.decode(), "new_username") == auth.USERNAME_ERROR
    assert stored(database)["username"] == USERNAME
    assert database.users.count_documents({}) == 1


def test_username_change_rejects_the_same_name(client):
    """Changing to the current name is refused with its own message."""
    sign_up(client)

    response = change_username(client, USERNAME)

    assert response.status_code == 400
    assert error_for(response.data.decode(), "new_username") == account.SAME_USERNAME


def test_username_change_rejects_a_taken_name(app, client, database):
    """A name another user owns is refused and nobody's data changes."""
    sign_up(app.test_client(), "taken_name", "another password")
    sign_up(client)

    response = change_username(client, "taken_name")

    assert response.status_code == 400
    assert error_for(response.data.decode(), "new_username") == account.TAKEN_USERNAME
    assert stored(database)["username"] == USERNAME
    assert database.users.count_documents({"username": "taken_name"}) == 1
    assert check_password_hash(stored(database)["password_hash"], PASSWORD)


def test_username_change_shows_every_error_at_once(client):
    """A wrong password and a bad name are both reported."""
    sign_up(client)

    body = change_username(client, "no", password="wrong wrong").data.decode()

    assert error_for(body, "username_password") == account.WRONG_PASSWORD
    assert error_for(body, "new_username") == auth.USERNAME_ERROR


def test_usernames_stay_case_sensitive_when_changed(client, database):
    """Changing only the case is a real change, as at registration."""
    sign_up(client)

    assert change_username(client, "SAM_01").status_code == 302
    assert database.users.find_one({"username": "SAM_01"}) is not None


def test_password_change_stores_a_new_hash_and_keeps_this_session(client, database):
    """The new password works, the old one does not, and the user stays logged in."""
    sign_up(client)
    old_hash = stored(database)["password_hash"]

    response = change_password(client)

    user = stored(database)
    assert response.status_code == 302
    assert response.headers["Location"] == "/settings"
    assert user["password_hash"] != old_hash
    assert check_password_hash(user["password_hash"], NEW_PASSWORD)
    assert not check_password_hash(user["password_hash"], PASSWORD)
    body = client.get("/settings").data.decode()
    assert "Password changed. Your other devices have been signed out." in body
    assert NEW_PASSWORD not in body


def test_password_change_signs_out_other_devices(app, client):
    """A session started before the change stops working afterwards."""
    sign_up(client)
    other = app.test_client()
    other.post("/login", data={"username": USERNAME, "password": PASSWORD})
    assert other.get("/settings").status_code == 200

    change_password(client)

    assert other.get("/settings").status_code == 302
    assert client.get("/settings").status_code == 200


def test_password_change_then_login_uses_the_new_password(app, client):
    """Logging in again needs the new password."""
    sign_up(client)
    change_password(client)
    fresh = app.test_client()

    old = fresh.post("/login", data={"username": USERNAME, "password": PASSWORD})
    new = fresh.post("/login", data={"username": USERNAME, "password": NEW_PASSWORD})

    assert old.status_code == 401
    assert new.status_code == 302


def test_password_change_rejects_a_wrong_current_password(client, database):
    """A wrong current password changes nothing."""
    sign_up(client)
    old_hash = stored(database)["password_hash"]

    response = change_password(client, current="wrong wrong")

    body = response.data.decode()
    assert response.status_code == 400
    assert error_for(body, "current_password") == account.WRONG_PASSWORD
    assert error_for(body, "new_password") is None
    assert stored(database)["password_hash"] == old_hash


def test_password_change_rejects_a_short_new_password(client, database):
    """The new password must meet the registration minimum."""
    sign_up(client)
    old_hash = stored(database)["password_hash"]

    response = change_password(client, new="short")

    assert response.status_code == 400
    assert error_for(response.data.decode(), "new_password") == auth.PASSWORD_ERROR
    assert stored(database)["password_hash"] == old_hash


def test_password_change_accepts_the_minimum_length(client):
    """Exactly the minimum length is allowed."""
    sign_up(client)

    assert (
        change_password(client, new="x" * auth.MIN_PASSWORD_LENGTH).status_code == 302
    )


def test_password_change_rejects_reusing_the_current_password(client):
    """The new password has to differ from the current one."""
    sign_up(client)

    response = change_password(client, new=PASSWORD)

    assert response.status_code == 400
    assert error_for(response.data.decode(), "new_password") == account.SAME_PASSWORD


def test_password_change_rejects_a_mismatched_confirmation(client, database):
    """The confirmation must match the new password."""
    sign_up(client)
    old_hash = stored(database)["password_hash"]

    response = change_password(client, confirm="something else")

    assert response.status_code == 400
    assert error_for(response.data.decode(), "confirm_password") == account.MISMATCH
    assert stored(database)["password_hash"] == old_hash


def test_password_change_with_nothing_filled_in_shows_every_error(client):
    """An empty submission is a form error, not a crash."""
    sign_up(client)

    response = client.post("/settings/password", data={})

    body = response.data.decode()
    assert response.status_code == 400
    assert error_for(body, "current_password") == account.WRONG_PASSWORD
    assert error_for(body, "new_password") == auth.PASSWORD_ERROR
    assert error_for(body, "confirm_password") is None


def test_username_change_with_nothing_filled_in_shows_errors(client):
    """An empty submission is a form error, not a crash."""
    sign_up(client)

    response = client.post("/settings/username", data={})

    body = response.data.decode()
    assert response.status_code == 400
    assert error_for(body, "username_password") == account.WRONG_PASSWORD
    assert error_for(body, "new_username") == auth.USERNAME_ERROR


def test_passwords_are_never_echoed_back(client):
    """A failed submission does not put any password in the page."""
    sign_up(client)

    secrets = ("my wrong guess", "a long new secret", "a different confirm")

    password_form = client.post(
        "/settings/password",
        data={
            "current_password": secrets[0],
            "new_password": secrets[1],
            "confirm_password": secrets[2],
        },
    ).data.decode()
    username_form = change_username(client, "no", password=secrets[0]).data.decode()

    for body in (password_form, username_form):
        for secret in secrets:
            assert secret not in body


def test_sessions_without_a_fingerprint_are_signed_out(client, database):
    """An old session for a user with a password stops working."""
    sign_up(client)
    with client.session_transaction() as session:
        del session["fingerprint"]

    assert client.get("/settings").status_code == 302
    assert database.users.count_documents({}) == 1


def test_sessions_with_a_wrong_fingerprint_are_signed_out(client):
    """A session from before a password change stops working."""
    sign_up(client)
    with client.session_transaction() as session:
        session["fingerprint"] = "0" * 16

    assert client.get("/settings").status_code == 302


def test_a_user_with_no_password_needs_no_fingerprint(client, database, login):
    """The shared test login helper creates users without a password."""
    login(client, database, "helper")

    assert client.get("/settings").status_code == 200


def test_changes_only_touch_the_logged_in_user(app, client, database):
    """Another user's name and password are left exactly as they were."""
    sign_up(app.test_client(), "bystander", "bystander password")
    before = stored(database, "bystander")
    sign_up(client)

    change_username(client, "sam_02")
    change_password(client)

    assert stored(database, "bystander") == before
    assert check_password_hash(
        stored(database, "sam_02")["password_hash"], NEW_PASSWORD
    )


def test_changes_do_not_touch_a_user_created_later(app, client, database):
    """The same holds when the other user comes after the one changing."""
    sign_up(client)
    sign_up(app.test_client(), "bystander", "bystander password")
    before = stored(database, "bystander")

    change_username(client, "sam_02")
    change_password(client)

    assert stored(database, "bystander") == before
    assert database.users.count_documents({}) == 2


def test_failed_changes_do_not_sign_anyone_out(app, client):
    """Only a successful password change ends other sessions."""
    sign_up(client)
    other = app.test_client()
    other.post("/login", data={"username": USERNAME, "password": PASSWORD})

    change_password(client, current="wrong wrong")
    change_password(client, new="short")
    change_username(client, "no")

    assert other.get("/settings").status_code == 200
    assert client.get("/settings").status_code == 200


def test_username_change_keeps_this_device_signed_in(client):
    """The device that changed the name stays logged in."""
    sign_up(client)

    change_username(client, "sam_02")

    assert client.get("/settings").status_code == 200


def test_password_change_needs_the_confirmation_field(client, database):
    """A form with no confirmation at all is refused."""
    sign_up(client)
    old_hash = stored(database)["password_hash"]

    response = client.post(
        "/settings/password",
        data={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
    )

    assert response.status_code == 400
    assert error_for(response.data.decode(), "confirm_password") == account.MISMATCH
    assert stored(database)["password_hash"] == old_hash


@pytest.mark.parametrize("path", ["/settings/username", "/settings/password"])
def test_change_routes_do_not_accept_get(client, path):
    """The change endpoints are POST only."""
    sign_up(client)

    assert client.get(path).status_code == 405


def test_a_deleted_user_is_logged_out(client, database):
    """A session for a user who no longer exists is treated as logged out."""
    sign_up(client)
    database.users.delete_one({"username": USERNAME})

    assert client.get("/settings").headers["Location"] == "/login"
