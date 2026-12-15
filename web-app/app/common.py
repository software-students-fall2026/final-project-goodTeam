"""Helpers shared by every part of the web app."""

import hashlib
from datetime import datetime, timezone
from functools import wraps

from bson import ObjectId
from bson.errors import InvalidId
from flask import abort, current_app, g, redirect, session


def get_database():
    """Return the database stored in the app config."""
    return current_app.config["DATABASE"]


def utcnow():
    """Return the current UTC time as a naive datetime, like Mongo stores it."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def parse_object_id(value):
    """Return the ObjectId for a string, or None if it is not a valid id."""
    if value is None:
        return None
    try:
        return ObjectId(value)
    except (InvalidId, TypeError):
        return None


def session_fingerprint(user):
    """Return a short value that changes whenever the user's password changes."""
    password_hash = user.get("password_hash", "")
    return hashlib.sha256(password_hash.encode()).hexdigest()[:16]


def start_session(user):
    """Replace the session with a fresh one for the given user document."""
    session.clear()
    session["user_id"] = str(user["_id"])
    session["fingerprint"] = session_fingerprint(user)
    g.pop("current_user", None)


def current_user():
    """Return the logged-in user's document, or None."""
    if "current_user" not in g:
        user_id = parse_object_id(session.get("user_id"))
        user = None
        if user_id is not None:
            user = get_database().users.find_one({"_id": user_id})
        if user and user.get("password_hash"):
            if session.get("fingerprint") != session_fingerprint(user):
                user = None
        g.current_user = user
    return g.current_user


def login_required(view):
    """Redirect to the login page when nobody is logged in."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user() is None:
            return redirect("/login")
        return view(*args, **kwargs)

    return wrapped


def owned_monitor_or_404(monitor_id):
    """Return the monitor if the current user owns it, otherwise abort with 404."""
    user = current_user()
    object_id = parse_object_id(monitor_id)
    if user is None or object_id is None:
        abort(404)
    monitor = get_database().monitors.find_one(
        {"_id": object_id, "owner_id": user["_id"]}
    )
    if monitor is None:
        abort(404)
    return monitor
