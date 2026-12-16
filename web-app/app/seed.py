"""Starter data: a demo user, a few monitors and optional fake history."""

import argparse
import random
from datetime import timedelta

from werkzeug.security import generate_password_hash

from app import monitor_store
from app.common import utcnow
from app.main import connect_database

DEMO_USERNAME = "demo"
DEFAULT_PASSWORD = "demo-password-1"
DEFAULT_FLAKY_URL = "http://web-app:5000/demo/flaky"
HISTORY_HOURS = 24
MIN_HISTORY_STEP = 60
OUTAGE_AGE = timedelta(hours=6)
OUTAGE_LENGTH = timedelta(minutes=20)
FAILURE_ERROR = "Expected 200, got 503"


def monitor_specs(flaky_url):
    """Return the starter monitors as (form values, history pattern) pairs."""
    return [
        (
            {
                "name": "Example",
                "url": "https://example.com",
                "interval_seconds": 300,
                "expected_status": 200,
            },
            "up",
        ),
        (
            {
                "name": "Python.org",
                "url": "https://www.python.org",
                "interval_seconds": 300,
                "expected_status": 200,
            },
            "up",
        ),
        (
            {
                "name": "Flaky demo page",
                "url": flaky_url,
                "interval_seconds": 5,
                "expected_status": 200,
            },
            "flaky",
        ),
        (
            {
                "name": "Always failing",
                "url": "https://httpbin.org/status/503",
                "interval_seconds": 300,
                "expected_status": 200,
            },
            "down",
        ),
    ]


def get_or_create_user(database, password, now):
    """Return the demo user's id and whether it was just created."""
    user = database.users.find_one({"username": DEMO_USERNAME})
    if user:
        return user["_id"], False
    result = database.users.insert_one(
        {
            "username": DEMO_USERNAME,
            "password_hash": generate_password_hash(password),
            "created_at": now,
        }
    )
    return result.inserted_id, True


def get_or_create_monitor(database, owner_id, cleaned, now):
    """Return the monitor's id and whether it was created (id is None at the limit)."""
    existing = database.monitors.find_one(
        {"owner_id": owner_id, "name": cleaned["name"]}
    )
    if existing:
        return existing["_id"], False
    try:
        return monitor_store.create_monitor(database, owner_id, cleaned, now), True
    except monitor_store.MonitorLimitError:
        return None, False


def in_outage(now, when):
    """Return whether a check time falls in the flaky page's fake outage."""
    start = now - OUTAGE_AGE
    return start <= when < start + OUTAGE_LENGTH


def history_step(cleaned):
    """Return the seconds between fake checks, at least a minute apart."""
    return max(cleaned["interval_seconds"], MIN_HISTORY_STEP)


def fake_checks(monitor_id, cleaned, pattern, now):
    """Return a day of fake checks for one monitor, oldest first."""
    rng = random.Random(cleaned["name"])
    interval = history_step(cleaned)
    count = HISTORY_HOURS * 3600 // interval
    checks = []
    for age in range(count, 0, -1):
        when = now - timedelta(seconds=interval * age)
        failing = pattern == "down" or (pattern == "flaky" and in_outage(now, when))
        checks.append(
            {
                "monitor_id": monitor_id,
                "ok": not failing,
                "status_code": 503 if failing else 200,
                "response_ms": (
                    rng.randint(120, 400) if failing else rng.randint(60, 220)
                ),
                "error": FAILURE_ERROR if failing else None,
                "checked_at": when,
            }
        )
    return checks


def incidents_from(monitor_id, checks):
    """Return the incidents implied by runs of failing checks."""
    incidents = []
    current = None
    for check in checks:
        if check["ok"]:
            if current is not None:
                current["ended_at"] = check["checked_at"]
            current = None
            continue
        if current is None:
            current = {
                "monitor_id": monitor_id,
                "started_at": check["checked_at"],
                "ended_at": None,
                "last_error": check["error"],
            }
            incidents.append(current)
    return incidents


def trailing_failures(checks):
    """Return how many failing checks are at the end of the list."""
    count = 0
    for check in reversed(checks):
        if check["ok"]:
            break
        count += 1
    return count


def add_history(database, monitor_id, cleaned, pattern, now):
    """Insert fake checks and incidents unless the monitor already has checks."""
    if database.checks.find_one({"monitor_id": monitor_id}):
        return 0, 0
    checks = fake_checks(monitor_id, cleaned, pattern, now)
    incidents = incidents_from(monitor_id, checks)
    database.checks.insert_many(checks)
    if incidents:
        database.incidents.insert_many(incidents)
    next_check = checks[-1]["checked_at"] + timedelta(seconds=history_step(cleaned))
    database.monitors.update_one(
        {"_id": monitor_id},
        {
            "$set": {
                "consecutive_failures": trailing_failures(checks),
                "next_check_at": next_check,
            }
        },
    )
    return len(checks), len(incidents)


def seed(
    database,
    now,
    with_history=False,
    password=DEFAULT_PASSWORD,
    flaky_url=DEFAULT_FLAKY_URL,
):
    """Create the demo data that is missing and return how much was created."""
    database.users.create_index("username", unique=True)
    summary = {"users": 0, "monitors": 0, "checks": 0, "incidents": 0, "skipped": 0}
    owner_id, created = get_or_create_user(database, password, now)
    summary["users"] += created
    for cleaned, pattern in monitor_specs(flaky_url):
        monitor_id, created = get_or_create_monitor(database, owner_id, cleaned, now)
        if monitor_id is None:
            summary["skipped"] += 1
            continue
        summary["monitors"] += created
        if with_history:
            checks, incidents = add_history(database, monitor_id, cleaned, pattern, now)
            summary["checks"] += checks
            summary["incidents"] += incidents
    return summary


def build_parser():
    """Return the command line parser."""
    parser = argparse.ArgumentParser(
        description="Create a demo user, a few monitors and optional fake history."
    )
    parser.add_argument(
        "--with-history",
        action="store_true",
        help="also insert a day of fake checks and incidents",
    )
    parser.add_argument(
        "--password",
        default=DEFAULT_PASSWORD,
        help="password for the demo user, used only when it is created",
    )
    parser.add_argument(
        "--flaky-url",
        default=DEFAULT_FLAKY_URL,
        help="address of the flaky demo page, as the worker will reach it",
    )
    return parser


def main(argv=None):
    """Seed the database named in MONGO_URI and print what was created."""
    args = build_parser().parse_args(argv)
    summary = seed(
        connect_database(), utcnow(), args.with_history, args.password, args.flaky_url
    )
    print(
        f"Created {summary['users']} user, {summary['monitors']} monitors, "
        f"{summary['checks']} checks and {summary['incidents']} incidents; "
        f"skipped {summary['skipped']} monitors."
    )
    print(f"Log in as {DEMO_USERNAME}.")


if __name__ == "__main__":
    main()
