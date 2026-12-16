"""Database operations for creating, editing, pausing and deleting monitors."""

from datetime import timedelta

MAX_MONITORS_PER_USER = 5
FORM_FIELDS = ("name", "url", "interval_seconds", "expected_status")


class MonitorLimitError(Exception):
    """Raised when a user already has the maximum number of monitors."""


def _form_values(cleaned):
    """Return only the monitor form fields from cleaned form values."""
    return {field: cleaned[field] for field in FORM_FIELDS}


def _owned(owner_id, monitor_id):
    """Return a query matching one monitor that belongs to the owner."""
    return {"_id": monitor_id, "owner_id": owner_id}


def count_monitors(database, owner_id):
    """Return how many monitors the owner has."""
    return database.monitors.count_documents({"owner_id": owner_id})


def create_monitor(database, owner_id, cleaned, now):
    """Insert a new monitor for the owner and return its id."""
    if count_monitors(database, owner_id) >= MAX_MONITORS_PER_USER:
        raise MonitorLimitError(
            f"You can have at most {MAX_MONITORS_PER_USER} monitors."
        )
    document = {
        "owner_id": owner_id,
        **_form_values(cleaned),
        "paused": False,
        "next_check_at": now,
        "consecutive_failures": 0,
        "created_at": now,
    }
    return database.monitors.insert_one(document).inserted_id


def update_monitor(database, owner_id, monitor_id, cleaned, now):
    """Update the owner's monitor, schedule a new interval from now, return success."""
    monitor = database.monitors.find_one(_owned(owner_id, monitor_id))
    if monitor is None:
        return False
    changes = _form_values(cleaned)
    if monitor["interval_seconds"] != cleaned["interval_seconds"]:
        changes["next_check_at"] = now + timedelta(seconds=cleaned["interval_seconds"])
    database.monitors.update_one({"_id": monitor["_id"]}, {"$set": changes})
    return True


def set_paused(database, owner_id, monitor_id, paused, now):
    """Pause or resume the owner's monitor and return whether it exists."""
    changes = {"paused": True} if paused else {"paused": False, "next_check_at": now}
    result = database.monitors.update_one(
        _owned(owner_id, monitor_id), {"$set": changes}
    )
    return result.matched_count == 1


def toggle_pause(database, owner_id, monitor_id, now):
    """Flip the owner's monitor between paused and running; return the new state."""
    monitor = database.monitors.find_one(_owned(owner_id, monitor_id))
    if monitor is None:
        return None
    paused = not monitor["paused"]
    set_paused(database, owner_id, monitor_id, paused, now)
    return paused


def delete_monitor(database, owner_id, monitor_id):
    """Delete the owner's monitor with its checks and incidents; return success."""
    result = database.monitors.delete_one(_owned(owner_id, monitor_id))
    if result.deleted_count == 0:
        return False
    database.checks.delete_many({"monitor_id": monitor_id})
    database.incidents.delete_many({"monitor_id": monitor_id})
    return True
