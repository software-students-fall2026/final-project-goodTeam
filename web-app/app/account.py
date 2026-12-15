"""Account settings: change the username or the password."""

from flask import Blueprint, flash, redirect, render_template, request
from pymongo.errors import DuplicateKeyError
from werkzeug.security import check_password_hash, generate_password_hash

from app.auth import (
    MIN_PASSWORD_LENGTH,
    PASSWORD_ERROR,
    USERNAME_ERROR,
    USERNAME_PATTERN,
)
from app.common import current_user, get_database, login_required, start_session

bp = Blueprint("account", __name__)

WRONG_PASSWORD = "Incorrect password."
SAME_USERNAME = "That is already your username."
TAKEN_USERNAME = "That username is already taken."
SAME_PASSWORD = "Choose a password different from your current one."
MISMATCH = "The passwords do not match."


def render_settings(errors=None, new_username="", status=200):
    """Render the settings page with the rules the page script checks."""
    html = render_template(
        "settings.html",
        errors=errors or {},
        new_username=new_username,
        username_pattern=USERNAME_PATTERN.pattern,
        username_error=USERNAME_ERROR,
        min_password_length=MIN_PASSWORD_LENGTH,
        password_error=PASSWORD_ERROR,
        mismatch_error=MISMATCH,
    )
    return html, status


def password_is_right(user, password):
    """Return whether the password matches the user's stored hash."""
    return check_password_hash(user.get("password_hash", ""), password)


@bp.get("/settings")
@login_required
def settings():
    """Show the account settings page."""
    return render_settings()


@bp.post("/settings/username")
@login_required
def change_username():
    """Change the username after checking the current password."""
    user = current_user()
    new_username = request.form.get("new_username", "")
    errors = {}
    if not password_is_right(user, request.form.get("username_password", "")):
        errors["username_password"] = WRONG_PASSWORD
    if not USERNAME_PATTERN.fullmatch(new_username):
        errors["new_username"] = USERNAME_ERROR
    elif new_username == user["username"]:
        errors["new_username"] = SAME_USERNAME
    if not errors:
        try:
            get_database().users.update_one(
                {"_id": user["_id"]}, {"$set": {"username": new_username}}
            )
        except DuplicateKeyError:
            errors["new_username"] = TAKEN_USERNAME
        else:
            flash(f"Your username is now {new_username}.", "success")
            return redirect("/settings")
    return render_settings(errors, new_username, 400)


@bp.post("/settings/password")
@login_required
def change_password():
    """Change the password after checking the current one."""
    user = current_user()
    current = request.form.get("current_password", "")
    new = request.form.get("new_password", "")
    errors = {}
    if not password_is_right(user, current):
        errors["current_password"] = WRONG_PASSWORD
    if len(new) < MIN_PASSWORD_LENGTH:
        errors["new_password"] = PASSWORD_ERROR
    elif new == current:
        errors["new_password"] = SAME_PASSWORD
    if new != request.form.get("confirm_password", ""):
        errors["confirm_password"] = MISMATCH
    if errors:
        return render_settings(errors, status=400)
    changed = {**user, "password_hash": generate_password_hash(new)}
    get_database().users.update_one(
        {"_id": user["_id"]}, {"$set": {"password_hash": changed["password_hash"]}}
    )
    start_session(changed)
    flash("Password changed. Your other devices have been signed out.", "success")
    return redirect("/settings")
