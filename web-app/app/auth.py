"""Accounts: register, log in, log out and the home redirect."""

import re

from flask import Blueprint, flash, redirect, render_template, request, session
from pymongo.errors import DuplicateKeyError
from werkzeug.security import check_password_hash, generate_password_hash

from app.common import current_user, get_database, utcnow

bp = Blueprint("auth", __name__)

USERNAME_PATTERN = re.compile(r"[A-Za-z0-9_]{3,30}")
MIN_PASSWORD_LENGTH = 8
USERNAME_ERROR = "Use 3 to 30 characters: letters, digits and underscores only."
PASSWORD_ERROR = f"Use at least {MIN_PASSWORD_LENGTH} characters for the password."
LOGIN_ERROR = "Invalid username or password."
UNKNOWN_USER_HASH = generate_password_hash("not-a-real-password")


def validate_registration(username, password):
    """Return a dict mapping field names to error messages (empty if valid)."""
    errors = {}
    if not USERNAME_PATTERN.fullmatch(username):
        errors["username"] = USERNAME_ERROR
    if len(password) < MIN_PASSWORD_LENGTH:
        errors["password"] = PASSWORD_ERROR
    return errors


def render_register(errors, username, status=200):
    """Render the sign-up form with the rules the page script checks."""
    html = render_template(
        "register.html",
        errors=errors,
        username=username,
        username_pattern=USERNAME_PATTERN.pattern,
        username_error=USERNAME_ERROR,
        min_password_length=MIN_PASSWORD_LENGTH,
        password_error=PASSWORD_ERROR,
    )
    return html, status


def start_session(user_id):
    """Replace the session with a fresh one for the given user."""
    session.clear()
    session["user_id"] = str(user_id)


@bp.get("/")
def home():
    """Send the visitor to the dashboard or the login page."""
    return redirect("/dashboard" if current_user() else "/login")


@bp.route("/register", methods=["GET", "POST"])
def register():
    """Show the sign-up form and create the account."""
    if current_user():
        return redirect("/dashboard")
    if request.method == "GET":
        return render_register({}, "")

    username = request.form.get("username", "")
    password = request.form.get("password", "")
    errors = validate_registration(username, password)
    if not errors:
        try:
            result = get_database().users.insert_one(
                {
                    "username": username,
                    "password_hash": generate_password_hash(password),
                    "created_at": utcnow(),
                }
            )
        except DuplicateKeyError:
            errors["username"] = "That username is already taken."
        else:
            start_session(result.inserted_id)
            flash(f"Welcome, {username}!", "success")
            return redirect("/dashboard")
    return render_register(errors, username, 400)


@bp.route("/login", methods=["GET", "POST"])
def login():
    """Show the login form and check the credentials."""
    if current_user():
        return redirect("/dashboard")
    if request.method == "GET":
        return render_template("login.html", error=None, username="")

    username = request.form.get("username", "")
    password = request.form.get("password", "")
    user = get_database().users.find_one({"username": username})
    password_hash = user["password_hash"] if user else UNKNOWN_USER_HASH
    if check_password_hash(password_hash, password) and user:
        start_session(user["_id"])
        return redirect("/dashboard")
    return render_template("login.html", error=LOGIN_ERROR, username=username), 401


@bp.post("/logout")
def logout():
    """End the session and return to the login page."""
    session.clear()
    flash("You have been logged out.", "success")
    return redirect("/login")
