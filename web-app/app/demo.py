"""Routes for the flaky demo page that can be switched up or down."""

from flask import Blueprint, flash, redirect, render_template

from app import common

bp = Blueprint("demo", __name__)

STATE_NAME = "flaky"


def is_up(database):
    """Return whether the demo page is up; a missing state counts as up."""
    state = database.demo_state.find_one({"name": STATE_NAME})
    if state is None or "up" not in state:
        return True
    return bool(state["up"])


@bp.get("/demo/flaky")
def flaky():
    """Show the demo state with 200 when it is up and 503 when it is down."""
    up = is_up(common.get_database())
    return render_template("demo.html", up=up), 200 if up else 503


@bp.post("/demo/flaky/toggle")
@common.login_required
def toggle():
    """Flip the demo state and go back to the demo page."""
    database = common.get_database()
    new_up = not is_up(database)
    database.demo_state.update_one(
        {"name": STATE_NAME}, {"$set": {"up": new_up}}, upsert=True
    )
    flash(f"Demo page is now {'up' if new_up else 'down'}.", "success")
    return redirect("/demo/flaky")
