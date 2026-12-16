"""Routes for the flaky demo page that flips between up and down on a timer."""

from flask import Blueprint, make_response, render_template

from app import common

bp = Blueprint("demo", __name__)

PHASE_SECONDS = 10
CYCLE_SECONDS = 2 * PHASE_SECONDS


def phase(now):
    """Return whether the page is up and the seconds left in the current phase."""
    seconds = int(now.timestamp()) % CYCLE_SECONDS
    return seconds < PHASE_SECONDS, PHASE_SECONDS - seconds % PHASE_SECONDS


@bp.get("/demo/flaky")
def flaky():
    """Show the demo state with 200 when it is up and 503 when it is down."""
    up, seconds_left = phase(common.utcnow())
    response = make_response(
        render_template(
            "demo.html", up=up, seconds_left=seconds_left, phase_seconds=PHASE_SECONDS
        ),
        200 if up else 503,
    )
    response.headers["Cache-Control"] = "no-store"
    return response
