"""Routes for the monitor detail page and its chart data."""

from datetime import timedelta, timezone

from flask import Blueprint, abort, jsonify, render_template, request

from app import common, stats

bp = Blueprint("insights", __name__)

ALLOWED_HOURS = {"1", "24", "168"}
RECENT_LIMIT = 20
LINK_SCHEMES = ("http://", "https://")


def iso_utc(moment):
    """Return a naive UTC datetime as ISO text in whole seconds ending in Z."""
    return moment.replace(tzinfo=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def is_web_url(url):
    """Return whether url starts with http:// or https://, ignoring case."""
    return isinstance(url, str) and url.lower().startswith(LINK_SCHEMES)


def checks_since(database, monitor_id, start):
    """Return the monitor's checks from start onwards, oldest first."""
    return list(
        database.checks.find(
            {"monitor_id": monitor_id, "checked_at": {"$gte": start}}
        ).sort("checked_at", 1)
    )


@bp.get("/api/monitors/<monitor_id>/checks")
@common.login_required
def chart_checks(monitor_id):
    """Return the monitor's checks in the last 1, 24 or 168 hours as JSON."""
    monitor = common.owned_monitor_or_404(monitor_id)
    hours = request.args.get("hours", "24")
    if hours not in ALLOWED_HOURS:
        abort(400)
    start = common.utcnow() - timedelta(hours=int(hours))
    checks = checks_since(common.get_database(), monitor["_id"], start)
    return jsonify(
        checks=[
            {
                "t": iso_utc(check["checked_at"]),
                "ok": bool(check.get("ok")),
                "ms": check.get("response_ms"),
            }
            for check in checks
        ]
    )


@bp.get("/monitors/<monitor_id>")
@common.login_required
def detail(monitor_id):
    """Show a monitor's status, uptime, recent checks and incidents."""
    monitor = common.owned_monitor_or_404(monitor_id)
    database = common.get_database()
    now = common.utcnow()
    week = checks_since(database, monitor["_id"], now - timedelta(days=7))
    day_start = now - timedelta(hours=24)
    day = [check for check in week if check["checked_at"] >= day_start]
    hour_start = now - timedelta(hours=1)
    hour = [check for check in day if check["checked_at"] >= hour_start]
    recent = list(
        database.checks.find({"monitor_id": monitor["_id"]})
        .sort("checked_at", -1)
        .limit(RECENT_LIMIT)
    )
    incidents = list(
        database.incidents.find({"monitor_id": monitor["_id"]}).sort("started_at", -1)
    )
    for incident in incidents:
        incident["duration"] = stats.format_duration(
            incident["started_at"], incident.get("ended_at"), now
        )
    open_incident = next(
        (incident for incident in incidents if incident.get("ended_at") is None),
        None,
    )
    status = stats.monitor_status(monitor, recent[0] if recent else None, open_incident)
    return render_template(
        "detail.html",
        monitor=monitor,
        status=status,
        link_url=is_web_url(monitor.get("url")),
        uptime_1h=stats.uptime_percent(hour),
        uptime_24h=stats.uptime_percent(day),
        uptime_7d=stats.uptime_percent(week),
        average_ms=stats.average_response(day),
        recent=recent,
        incidents=incidents,
    )
