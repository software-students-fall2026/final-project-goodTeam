"""Tests for registration, login and logout."""

from datetime import datetime
from unittest.mock import patch

import pytest
from pymongo.errors import DuplicateKeyError
from werkzeug.security import check_password_hash

from app import auth

VALID = {"username": "sam_01", "password": "correct horse"}


def register(client, username=VALID["username"], password=VALID["password"]):
    """Post the registration form."""
    return client.post("/register", data={"username": username, "password": password})


def log_in(client, username=VALID["username"], password=VALID["password"]):
    """Post the login form."""
    return client.post("/login", data={"username": username, "password": password})


def assert_logged_out(client):
    """Check that the session holds no user."""
    with client.session_transaction() as session:
        assert "user_id" not in session


def test_register_form_is_shown(client):
    """The registration page lists both fields."""
    body = client.get("/register").data

    assert b'name="username"' in body
    assert b'name="password"' in body


def test_register_creates_a_user_and_logs_in(client, database):
    """A valid sign-up stores a hashed password and starts a session."""
    response = register(client)

    user = database.users.find_one({"username": "sam_01"})
    assert response.status_code == 302
    assert response.headers["Location"] == "/dashboard"
    assert user["password_hash"] != VALID["password"]
    assert check_password_hash(user["password_hash"], VALID["password"])
    assert isinstance(user["created_at"], datetime)
    with client.session_transaction() as session:
        assert session["user_id"] == str(user["_id"])


def test_register_welcomes_the_new_user(client):
    """The next page greets the new user."""
    register(client)

    with client.session_transaction() as session:
        assert ("success", "Welcome, sam_01!") in session["_flashes"]


@pytest.mark.parametrize(
    "username",
    [
        "",
        "ab",
        "a" * 31,
        "has space",
        "dash-ed",
        "semi;colon",
        "ünïcode",
        "<b>",
        "abc\n",
    ],
)
def test_register_rejects_bad_usernames(client, database, username):
    """Usernames must be 3 to 30 letters, digits or underscores."""
    response = register(client, username=username)

    assert response.status_code == 400
    assert b"3 to 30 characters" in response.data
    assert database.users.count_documents({}) == 0
    assert_logged_out(client)


@pytest.mark.parametrize("username", ["abc", "a" * 30, "A_b_9"])
def test_register_accepts_boundary_usernames(client, database, username):
    """The shortest and longest allowed names work."""
    assert register(client, username=username).status_code == 302
    assert database.users.count_documents({"username": username}) == 1


@pytest.mark.parametrize("password", ["", "short", "1234567"])
def test_register_rejects_short_passwords(client, database, password):
    """Passwords need at least 8 characters."""
    response = register(client, password=password)

    assert response.status_code == 400
    assert b"at least 8 characters for the password" in response.data
    assert database.users.count_documents({}) == 0
    assert_logged_out(client)


def test_register_accepts_an_eight_character_password(client):
    """Exactly 8 characters is allowed."""
    assert register(client, password="12345678").status_code == 302


def test_register_shows_both_errors_and_keeps_the_username(client):
    """Both problems are reported, the name is kept and the password is not."""
    response = register(client, username="a b", password="pw")

    body = response.data.decode()
    assert "3 to 30 characters" in body
    assert "at least 8 characters" in body
    assert 'value="a b"' in body
    assert "pw</" not in body
    assert 'value="pw"' not in body


def test_register_rejects_a_duplicate_username(client, database):
    """A taken name is refused and the first account is untouched."""
    register(client)
    client.post("/logout")

    response = register(client, password="another password")

    assert response.status_code == 400
    assert b"already taken" in response.data
    assert database.users.count_documents({}) == 1
    assert_logged_out(client)
    first = database.users.find_one({"username": "sam_01"})
    assert check_password_hash(first["password_hash"], VALID["password"])


def test_register_handles_a_sign_up_race(client, monkeypatch, database):
    """If the unique index rejects the insert, the user sees the same message."""

    def fail(document):
        raise DuplicateKeyError("duplicate")

    monkeypatch.setattr(database.users, "insert_one", fail)

    response = register(client)

    assert response.status_code == 400
    assert b"already taken" in response.data
    assert_logged_out(client)


def test_register_escapes_the_username_in_the_form(client):
    """A hostile username is shown escaped when the form is redisplayed."""
    body = register(client, username='"><script>x</script>').data.decode()

    assert "<script>x</script>" not in body


def test_login_form_is_shown(client):
    """The login page lists both fields."""
    body = client.get("/login").data

    assert b'name="username"' in body
    assert b'name="password"' in body


def test_login_succeeds_with_the_right_password(client, database):
    """Correct credentials start a session and go to the dashboard."""
    register(client)
    client.post("/logout")

    response = log_in(client)

    assert response.status_code == 302
    assert response.headers["Location"] == "/dashboard"
    with client.session_transaction() as session:
        user = database.users.find_one({"username": "sam_01"})
        assert session["user_id"] == str(user["_id"])


@pytest.mark.parametrize(
    "username, password",
    [("sam_01", "wrong password"), ("nobody", "correct horse"), ("", "")],
)
def test_login_failure_uses_one_generic_message(client, username, password):
    """Wrong password, unknown user and empty fields all look the same."""
    register(client)
    client.post("/logout")

    response = log_in(client, username, password)

    assert response.status_code == 401
    assert auth.LOGIN_ERROR.encode() in response.data
    with client.session_transaction() as session:
        assert "user_id" not in session


def test_login_failure_responses_do_not_reveal_which_part_was_wrong(client):
    """The page for a wrong password and for an unknown user is the same."""
    register(client)
    client.post("/logout")
    client.get("/login")

    wrong_password = log_in(client, "sam_01", "wrong password").data
    unknown_user = log_in(client, "sam_02", "wrong password").data

    assert wrong_password.replace(b"sam_01", b"x") == unknown_user.replace(
        b"sam_02", b"x"
    )


def test_login_with_the_placeholder_password_does_not_work_for_unknown_users(client):
    """The timing-equalising hash must never let an unknown user in."""
    response = log_in(client, "nobody", "not-a-real-password")

    assert response.status_code == 401
    assert auth.LOGIN_ERROR.encode() in response.data
    assert_logged_out(client)


def test_the_placeholder_hash_is_a_real_password_hash():
    """The dummy hash must be a genuine hash, or the timing trick does nothing."""
    assert auth.UNKNOWN_USER_HASH.startswith(("scrypt:", "pbkdf2:"))


def test_login_checks_a_password_hash_even_for_unknown_users(client):
    """An unknown user still costs a hash check, so timing does not reveal them."""
    with patch.object(auth, "check_password_hash", return_value=False) as check:
        log_in(client, "nobody", "whatever password")

    check.assert_called_once_with(auth.UNKNOWN_USER_HASH, "whatever password")


def test_login_replaces_the_old_session(client, database):
    """Logging in clears whatever was in the session before."""
    register(client)
    client.post("/logout")
    with client.session_transaction() as session:
        session["leftover"] = "x"

    log_in(client)

    with client.session_transaction() as session:
        assert "leftover" not in session
    assert database.users.count_documents({}) == 1


@pytest.mark.parametrize("path", ["/login", "/register"])
def test_logged_in_users_are_sent_to_the_dashboard(client, database, login, path):
    """The sign-up and login pages are skipped when already logged in."""
    login(client, database)

    response = client.get(path)

    assert response.status_code == 302
    assert response.headers["Location"] == "/dashboard"


def test_logout_clears_the_session(client, database, login):
    """POST /logout ends the session and returns to the login page."""
    login(client, database)

    response = client.post("/logout")

    assert response.status_code == 302
    assert response.headers["Location"] == "/login"
    with client.session_transaction() as session:
        assert "user_id" not in session


def test_logout_only_accepts_post(client, database, login):
    """A GET to /logout is refused and does not log the user out."""
    login(client, database)

    assert client.get("/logout").status_code == 405
    with client.session_transaction() as session:
        assert "user_id" in session


def test_home_redirects_logged_out_visitors_to_login(client):
    """Visitors without a session go to the login page."""
    response = client.get("/")

    assert response.status_code == 302
    assert response.headers["Location"] == "/login"


def test_home_redirects_logged_in_users_to_the_dashboard(client, database, login):
    """Logged-in users go to the dashboard."""
    login(client, database)

    response = client.get("/")

    assert response.status_code == 302
    assert response.headers["Location"] == "/dashboard"


def test_register_and_login_switch_between_users(client, database):
    """With two users, each login uses its own hash and its own id."""
    register(client, "first_user", "first password")
    client.post("/logout")
    register(client, "second_user", "second password")
    client.post("/logout")
    first = database.users.find_one({"username": "first_user"})
    second = database.users.find_one({"username": "second_user"})

    assert log_in(client, "second_user", "first password").status_code == 401
    log_in(client, "second_user", "second password")
    with client.session_transaction() as session:
        assert session["user_id"] == str(second["_id"])
    client.post("/logout")
    log_in(client, "first_user", "first password")
    with client.session_transaction() as session:
        assert session["user_id"] == str(first["_id"])


def test_usernames_are_case_sensitive(client, database):
    """Sam and sam are different accounts, matching the unique index."""
    register(client, "Sam_01")
    client.post("/logout")

    assert register(client, "sam_01").status_code == 302
    assert database.users.count_documents({}) == 2
    client.post("/logout")
    assert log_in(client, "SAM_01", VALID["password"]).status_code == 401


@pytest.mark.parametrize(
    "path, status, message",
    [
        ("/register", 400, b"3 to 30 characters"),
        ("/login", 401, auth.LOGIN_ERROR.encode()),
    ],
)
def test_posting_missing_fields_shows_the_form_error(client, path, status, message):
    """A post with no fields at all shows the normal form error page."""
    response = client.post(path, data={})

    assert response.status_code == status
    assert message in response.data


@pytest.mark.parametrize("path", ["/register", "/login"])
def test_posting_while_logged_in_changes_nothing(client, database, login, path):
    """A logged-in post redirects without creating users or switching accounts."""
    own_id = login(client, database)

    response = client.post(path, data={"username": "other_user", "password": "x" * 9})

    assert response.status_code == 302
    assert response.headers["Location"] == "/dashboard"
    assert database.users.count_documents({}) == 1
    with client.session_transaction() as session:
        assert session["user_id"] == own_id


def test_login_page_escapes_the_username_and_never_echoes_the_password(client):
    """A failed login redisplays the name escaped and the password not at all."""
    body = log_in(client, '"><script>x</script>', "secret password").data.decode()

    assert "<script>x</script>" not in body
    assert "&lt;script&gt;x&lt;/script&gt;" in body
    assert "secret password" not in body


def test_register_page_never_echoes_the_password(client):
    """A failed sign-up does not send the password back."""
    body = register(client, username="a b", password="secret password").data.decode()

    assert "secret password" not in body


def test_logout_flash_is_shown_on_the_login_page(client, database, login):
    """After logging out, the login page says so once."""
    login(client, database)

    page = client.post("/logout", follow_redirects=True).data.decode()

    assert "You have been logged out." in page
    assert "You have been logged out." not in client.get("/login").data.decode()


def test_logout_when_logged_out_is_harmless(client):
    """Posting to /logout without a session still redirects to the login page."""
    response = client.post("/logout")

    assert response.status_code == 302
    assert response.headers["Location"] == "/login"


def error_tag(body, element_id):
    """Return the opening tag of the error paragraph with the given id."""
    start = body.index(f'<p class="error" id="{element_id}"')
    return body[start : body.index(">", start) + 1]


@pytest.mark.parametrize("path", ["/register", "/login"])
def test_forms_turn_off_browser_validation_popups(client, path):
    """The forms opt out of the browser's own bubbles and load the page script."""
    body = client.get(path).data.decode()

    assert "novalidate" in body
    assert "data-validate" in body
    assert "/static/form-errors.js" in body
    for attribute in (" required", "minlength=", "maxlength=", " pattern="):
        assert attribute not in body


@pytest.mark.parametrize("path", ["/register", "/login"])
def test_error_text_is_hidden_until_something_is_wrong(client, path):
    """Every error paragraph starts hidden on a fresh form."""
    body = client.get(path).data.decode()

    assert body.count('class="error"') >= 2
    for tag in body.split("<p ")[1:]:
        if tag.startswith('class="error"'):
            assert " hidden" in tag.split(">")[0]


def test_register_errors_are_shown_above_their_own_field(client):
    """A server-side error is visible, sits above its field and clears on edit."""
    body = register(client, username="a b", password="pw").data.decode()

    for name, message in (
        ("username", auth.USERNAME_ERROR),
        ("password", auth.PASSWORD_ERROR),
    ):
        tag = error_tag(body, f"{name}-error")
        assert " hidden" not in tag
        assert f'data-clear-on="{name}"' in tag
        assert body.index(f'id="{name}-error"') < body.index(f'id="{name}"')
        assert message in body


def test_register_only_shows_the_error_for_the_wrong_field(client):
    """A valid username keeps its error hidden while the password error shows."""
    body = register(client, password="pw").data.decode()

    assert " hidden" in error_tag(body, "username-error")
    assert " hidden" not in error_tag(body, "password-error")


def test_register_page_carries_the_rules_the_script_checks(client):
    """The script gets its rules and messages from the server's own constants."""
    body = client.get("/register").data.decode()

    assert f'data-pattern="{auth.USERNAME_PATTERN.pattern}"' in body
    assert f'data-min-length="{auth.MIN_PASSWORD_LENGTH}"' in body
    assert f'data-message="{auth.USERNAME_ERROR}"' in body
    assert f'data-message="{auth.PASSWORD_ERROR}"' in body


def test_login_error_is_above_the_fields_and_clears_on_either_edit(client):
    """The generic login error shows first and clears when either field changes."""
    body = log_in(client, "nobody", "wrong password").data.decode()

    tag = error_tag(body, "login-error")
    assert " hidden" not in tag
    assert 'data-clear-on="username password"' in tag
    assert auth.LOGIN_ERROR in body
    assert body.index('id="login-error"') < body.index('id="username"')


def test_login_page_has_per_field_messages_for_the_script(client):
    """Empty login fields get their own message from the script."""
    body = client.get("/login").data.decode()

    assert 'data-message="Enter your username."' in body
    assert 'data-message="Enter your password."' in body
    assert " hidden" in error_tag(body, "login-error")


def test_static_files_are_served(client):
    """The form script and the stylesheet are reachable."""
    script = client.get("/static/form-errors.js")
    css = client.get("/static/style.css")

    assert script.status_code == 200
    assert b"data-validate" in script.data
    assert css.status_code == 200
    assert b".error" in css.data
    assert b"[hidden]" in css.data
    script.close()
    css.close()


@pytest.mark.parametrize("path", ["/register", "/login"])
def test_every_input_is_marked_required_for_the_script(client, path):
    """Both fields on each form are checked by the page script."""
    body = client.get(path).data.decode()

    for field in ("username", "password"):
        start = body.index(f'<input id="{field}"')
        assert "data-required" in body[start : body.index(">", start)]
