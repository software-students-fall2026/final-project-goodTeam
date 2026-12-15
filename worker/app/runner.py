"""Finds the monitors that are due and checks them."""

import logging
from datetime import timedelta

from app.checker import check_url
from app.incidents import record_result

CHECK_LIFETIME = timedelta(days=7)

logger = logging.getLogger(__name__)


def ensure_indexes(database):
    """Create the indexes for monitors, checks and incidents if missing."""
    database.monitors.create_index("next_check_at")
    database.checks.create_index([("monitor_id", 1), ("checked_at", 1)])
    database.checks.create_index(
        "checked_at", expireAfterSeconds=int(CHECK_LIFETIME.total_seconds())
    )
    database.incidents.create_index([("monitor_id", 1), ("started_at", 1)])


def process_monitor(database, monitor, now, check):
    """Schedule the next check of a monitor, then check it, store and log the result."""
    next_check_at = now + timedelta(seconds=monitor["interval_seconds"])
    database.monitors.update_one(
        {"_id": monitor["_id"]}, {"$set": {"next_check_at": next_check_at}}
    )
    result = check(monitor["url"], monitor["expected_status"])
    record_result(database, monitor, result, now)
    logger.info(
        "Checked monitor %s: %s, status %s, %s ms, error: %s",
        monitor["_id"],
        "ok" if result["ok"] else "failed",
        result["status_code"],
        result["response_ms"],
        result["error"],
    )


def run_once(database, now, check=check_url):
    """Check every due monitor; log an error in one and carry on with the rest."""
    due = {"paused": False, "next_check_at": {"$lte": now}}
    for monitor in list(database.monitors.find(due).sort("next_check_at", 1)):
        try:
            process_monitor(database, monitor, now, check)
        except Exception:  # pylint: disable=broad-exception-caught
            logger.exception("Could not process monitor %s", monitor["_id"])
