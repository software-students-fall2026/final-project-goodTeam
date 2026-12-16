"""Routes for the dashboard and for managing monitors."""

from datetime import timedelta

from flask import Blueprint, abort, flash, redirect, render_template, request

from app import insights, monitor_store, stats
from app.common import (
    current_user,
    get_database,
    login_required,
    owned_monitor_or_404,
    utcnow,
)
from app.monitor_form import (
    ALLOWED_INTERVALS,
    DEFAULT_EXPECTED_STATUS,
    NAME_MAX_LENGTH,
    validate_monitor_form,
)

bp = Blueprint("monitors", __name__)

NEW_MONITOR = {"interval_seconds": 300, "expected_status": DEFAULT_EXPECTED_STATUS}


def render_form(values, errors=None, monitor=None, status=200):
    """Render the monitor form; monitor is the one being edited, or None."""
    html = render_template(
        "monitor_form.html",
        values=values,
        errors=errors or {},
        monitor=monitor,
        intervals=ALLOWED_INTERVALS,
        name_max_length=NAME_MAX_LENGTH,
    )
    return html, status


def monitor_summary(database, monitor, now):
    """Return what the dashboard shows for one monitor, using the last 24 hours."""
    monitor_id = monitor["_id"]
    day = insights.checks_since(database, monitor_id, now - timedelta(hours=24))
    latest = database.checks.find_one(
        {"monitor_id": monitor_id}, sort=[("checked_at", -1)]
    )
    incident = database.incidents.find_one({"monitor_id": monitor_id, "ended_at": None})
    return {
        "id": monitor_id,
        "name": monitor["name"],
        "status": stats.monitor_status(monitor, latest, incident),
        "uptime": stats.uptime_percent(day),
        "average_ms": stats.average_response(day),
        "last_checked": latest["checked_at"] if latest else None,
    }


@bp.get("/dashboard")
@login_required
def dashboard():
    """List the user's monitors, oldest first, with their status and numbers."""
    database = get_database()
    now = utcnow()
    monitors = database.monitors.find({"owner_id": current_user()["_id"]}).sort(
        [("created_at", 1), ("_id", 1)]
    )
    rows = [monitor_summary(database, monitor, now) for monitor in monitors]
    return render_template("dashboard.html", monitors=rows)


@bp.get("/monitors/new")
@login_required
def new_monitor():
    """Show an empty monitor form."""
    return render_form(NEW_MONITOR)


@bp.post("/monitors/new")
@login_required
def create_monitor():
    """Create a monitor from the form, up to the limit per user."""
    cleaned, errors = validate_monitor_form(request.form)
    if not errors:
        try:
            monitor_id = monitor_store.create_monitor(
                get_database(), current_user()["_id"], cleaned, utcnow()
            )
        except monitor_store.MonitorLimitError as error:
            errors["limit"] = str(error)
        else:
            flash(f"Added {cleaned['name']}.", "success")
            return redirect(f"/monitors/{monitor_id}")
    return render_form(request.form, errors, status=400)


@bp.get("/monitors/<monitor_id>/edit")
@login_required
def edit_monitor(monitor_id):
    """Show the form filled in with the monitor's values."""
    monitor = owned_monitor_or_404(monitor_id)
    return render_form(monitor, monitor=monitor)


@bp.post("/monitors/<monitor_id>/edit")
@login_required
def save_monitor(monitor_id):
    """Save the edited monitor."""
    monitor = owned_monitor_or_404(monitor_id)
    cleaned, errors = validate_monitor_form(request.form)
    if errors:
        return render_form(request.form, errors, monitor, 400)
    if not monitor_store.update_monitor(
        get_database(), monitor["owner_id"], monitor["_id"], cleaned, utcnow()
    ):
        abort(404)
    flash(f"Saved {cleaned['name']}.", "success")
    return redirect(f"/monitors/{monitor['_id']}")


@bp.post("/monitors/<monitor_id>/pause")
@login_required
def pause_monitor(monitor_id):
    """Pause a running monitor or resume a paused one."""
    monitor = owned_monitor_or_404(monitor_id)
    paused = monitor_store.toggle_pause(
        get_database(), monitor["owner_id"], monitor["_id"], utcnow()
    )
    if paused is None:
        abort(404)
    flash(f"{'Paused' if paused else 'Resumed'} {monitor['name']}.", "success")
    return redirect(f"/monitors/{monitor['_id']}")


@bp.post("/monitors/<monitor_id>/delete")
@login_required
def delete_monitor(monitor_id):
    """Delete a monitor with its checks and incidents."""
    monitor = owned_monitor_or_404(monitor_id)
    if not monitor_store.delete_monitor(
        get_database(), monitor["owner_id"], monitor["_id"]
    ):
        abort(404)
    flash(f"Deleted {monitor['name']}.", "success")
    return redirect("/dashboard")
