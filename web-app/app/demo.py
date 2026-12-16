"""Routes for the flaky demo page that can be switched up or down."""

from flask import (
    Blueprint,
    abort,
    flash,
    make_response,
    redirect,
    render_template,
    request,
)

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
    response = make_response(render_template("demo.html", up=up), 200 if up else 503)
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.post("/demo/flaky/toggle")
@common.login_required
def toggle():
    """Set the demo state the form asks for and go back to the demo page."""
    wanted = request.form.get("state")
    if wanted not in ("up", "down"):
        abort(400)
    new_up = wanted == "up"
    common.get_database().demo_state.update_one(
        {"name": STATE_NAME}, {"$set": {"up": new_up}}, upsert=True
    )
    flash(f"Demo page is now {'up' if new_up else 'down'}.", "success")
    return redirect("/demo/flaky")
