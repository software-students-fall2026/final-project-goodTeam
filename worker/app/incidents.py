"""Stores check results and opens and closes incidents."""

from pymongo import ReturnDocument

FAILURES_TO_OPEN = 3


def update_failure_count(database, monitor_id, ok):
    """Reset or raise the failure count; return it, or None if the monitor is gone."""
    change = (
        {"$set": {"consecutive_failures": 0}}
        if ok
        else {"$inc": {"consecutive_failures": 1}}
    )
    monitor = database.monitors.find_one_and_update(
        {"_id": monitor_id}, change, return_document=ReturnDocument.AFTER
    )
    return None if monitor is None else monitor["consecutive_failures"]


def record_result(database, monitor, result, now):
    """Store a check and update its incident; clean up if the monitor is deleted."""
    monitor_id = monitor["_id"]
    failures = update_failure_count(database, monitor_id, result["ok"])
    if failures is None:
        return
    check_id = database.checks.insert_one(
        {
            "monitor_id": monitor_id,
            "ok": result["ok"],
            "status_code": result["status_code"],
            "response_ms": result["response_ms"],
            "error": result["error"],
            "checked_at": now,
        }
    ).inserted_id
    new_incident_id = None
    open_incident = {"monitor_id": monitor_id, "ended_at": None}
    if result["ok"]:
        database.incidents.update_one(open_incident, {"$set": {"ended_at": now}})
    else:
        new_incident_id = database.incidents.update_one(
            open_incident,
            {
                "$set": {"last_error": result["error"]},
                "$setOnInsert": {"started_at": now},
            },
            upsert=failures >= FAILURES_TO_OPEN,
        ).upserted_id
    if database.monitors.find_one({"_id": monitor_id}, {"_id": 1}) is None:
        database.checks.delete_one({"_id": check_id})
        if new_incident_id is not None:
            database.incidents.delete_one({"_id": new_incident_id})
