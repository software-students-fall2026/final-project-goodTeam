"""Tests for the starter data script."""

import runpy
import sys
from datetime import datetime, timedelta

import mongomock
import pytest
from werkzeug.security import check_password_hash

from app import monitor_store, seed

NOW = datetime(2026, 12, 15, 12, 0, 0)
TTL = timedelta(days=7)
MONITOR_FIELDS = {
    "owner_id",
    "name",
    "url",
    "interval_seconds",
    "expected_status",
    "paused",
    "next_check_at",
    "consecutive_failures",
    "created_at",
}
CHECK_FIELDS = {
    "monitor_id",
    "ok",
    "status_code",
    "response_ms",
    "error",
    "checked_at",
}
INCIDENT_FIELDS = {"monitor_id", "started_at", "ended_at", "last_error"}


def snapshot(database):
    """Return every document in every collection the seed writes to."""
    return {
        name: sorted(database[name].find({}), key=lambda doc: str(doc["_id"]))
        for name in ("users", "monitors", "checks", "incidents")
    }


def monitor(database, name):
    """Return one seeded monitor by name."""
    return database.monitors.find_one({"name": name})


def test_seed_creates_the_demo_user_and_four_monitors(database):
    """A first run creates one user and the four starter monitors."""
    summary = seed.seed(database, NOW)

    assert summary == {
        "users": 1,
        "monitors": 4,
        "checks": 0,
        "incidents": 0,
        "skipped": 0,
    }
    user = database.users.find_one({})
    assert user["username"] == "demo"
    assert user["created_at"] == NOW
    names = sorted(doc["name"] for doc in database.monitors.find({}))
    assert names == ["Always failing", "Example", "Flaky demo page", "Python.org"]
    assert all(doc["owner_id"] == user["_id"] for doc in database.monitors.find({}))


def test_monitors_have_the_starting_fields_of_the_data_model(database):
    """Seeded monitors carry exactly the contract fields with starting values."""
    seed.seed(database, NOW)

    for doc in database.monitors.find({}):
        assert set(doc) - {"_id"} == MONITOR_FIELDS
        assert doc["paused"] is False
        assert doc["consecutive_failures"] == 0
        assert doc["next_check_at"] == NOW
        assert doc["created_at"] == NOW
        assert doc["expected_status"] == 200


def test_monitor_addresses_and_intervals(database):
    """The starter monitors point at the documented addresses and intervals."""
    seed.seed(database, NOW)

    assert monitor(database, "Example")["url"] == "https://example.com"
    assert monitor(database, "Python.org")["url"] == "https://www.python.org"
    assert (
        monitor(database, "Always failing")["url"] == "https://httpbin.org/status/503"
    )
    flaky = monitor(database, "Flaky demo page")
    assert flaky["url"] == "http://web-app:5000/demo/flaky"
    assert flaky["interval_seconds"] == 5
    assert monitor(database, "Example")["interval_seconds"] == 300


def test_monitors_stay_under_the_per_user_limit():
    """The starter set fits within the monitor limit."""
    assert len(seed.monitor_specs("http://x")) < monitor_store.MAX_MONITORS_PER_USER


def test_the_flaky_address_can_be_replaced(database):
    """A different address for the flaky page is used when given."""
    seed.seed(database, NOW, flaky_url="http://203.0.113.9/demo/flaky")

    assert (
        monitor(database, "Flaky demo page")["url"] == "http://203.0.113.9/demo/flaky"
    )


def test_the_default_password_works_and_is_stored_hashed(database):
    """The demo user can log in with the documented default password."""
    seed.seed(database, NOW)

    user = database.users.find_one({})
    assert seed.DEFAULT_PASSWORD == "demo-password-1"
    assert user["password_hash"] != seed.DEFAULT_PASSWORD
    assert check_password_hash(user["password_hash"], seed.DEFAULT_PASSWORD)


def test_a_given_password_replaces_the_default(database):
    """The password option is used when the user is created."""
    seed.seed(database, NOW, password="something else 9")

    user = database.users.find_one({})
    assert check_password_hash(user["password_hash"], "something else 9")
    assert not check_password_hash(user["password_hash"], seed.DEFAULT_PASSWORD)


@pytest.mark.parametrize("with_history", [False, True])
def test_running_twice_changes_nothing(database, with_history):
    """A second run creates nothing and leaves every document as it was."""
    seed.seed(database, NOW, with_history=with_history)
    before = snapshot(database)

    summary = seed.seed(database, NOW + timedelta(hours=1), with_history=with_history)

    assert summary == {
        "users": 0,
        "monitors": 0,
        "checks": 0,
        "incidents": 0,
        "skipped": 0,
    }
    assert snapshot(database) == before


def test_a_rerun_keeps_the_users_changes(database):
    """A changed password and an edited monitor survive a second run."""
    seed.seed(database, NOW)
    database.users.update_one({}, {"$set": {"password_hash": "changed"}})
    database.monitors.update_one(
        {"name": "Example"}, {"$set": {"url": "https://example.org", "paused": True}}
    )

    seed.seed(database, NOW, password="other password 1")

    assert database.users.find_one({})["password_hash"] == "changed"
    edited = monitor(database, "Example")
    assert edited["url"] == "https://example.org"
    assert edited["paused"] is True
    assert database.monitors.count_documents({}) == 4


def test_a_missing_monitor_is_added_on_a_rerun(database):
    """A starter monitor that was deleted comes back, and the others stay."""
    seed.seed(database, NOW)
    database.monitors.delete_one({"name": "Python.org"})

    summary = seed.seed(database, NOW)

    assert summary["monitors"] == 1
    assert database.monitors.count_documents({}) == 4


def test_only_the_demo_users_monitors_are_considered(database):
    """Another user's monitor with the same name does not stop the seed."""
    other = database.users.insert_one({"username": "someone"}).inserted_id
    monitor_store.create_monitor(
        database,
        other,
        {
            "name": "Example",
            "url": "https://other.example",
            "interval_seconds": 60,
            "expected_status": 200,
        },
        NOW,
    )

    summary = seed.seed(database, NOW)

    assert summary["monitors"] == 4
    assert database.monitors.count_documents({}) == 5


def test_the_monitor_limit_is_respected(database):
    """Monitors beyond the per-user limit are skipped, not created."""
    owner = seed.get_or_create_user(database, "pw", NOW)[0]
    for number in range(3):
        monitor_store.create_monitor(
            database,
            owner,
            {
                "name": f"Own {number}",
                "url": "https://own.example",
                "interval_seconds": 300,
                "expected_status": 200,
            },
            NOW,
        )

    summary = seed.seed(database, NOW)

    assert summary["monitors"] == 2
    assert summary["skipped"] == 2
    assert database.monitors.count_documents({"owner_id": owner}) == (
        monitor_store.MAX_MONITORS_PER_USER
    )


def test_the_username_index_is_unique(database):
    """The seed makes sure usernames cannot repeat."""
    seed.seed(database, NOW)

    assert database.users.index_information()["username_1"]["unique"] is True


def test_no_history_without_the_option(database):
    """Checks and incidents are only created with --with-history."""
    seed.seed(database, NOW)

    assert database.checks.count_documents({}) == 0
    assert database.incidents.count_documents({}) == 0


def test_history_has_a_day_of_checks_for_every_monitor(database):
    """A five minute monitor gets 288 checks and a one minute monitor 1440."""
    summary = seed.seed(database, NOW, with_history=True)

    per_monitor = {}
    for name in ("Example", "Python.org", "Always failing", "Flaky demo page"):
        per_monitor[name] = database.checks.count_documents(
            {"monitor_id": monitor(database, name)["_id"]}
        )
    assert per_monitor == {
        "Example": 288,
        "Python.org": 288,
        "Always failing": 288,
        "Flaky demo page": 1440,
    }
    assert summary["checks"] == sum(per_monitor.values())
    assert summary["checks"] == database.checks.count_documents({})


def test_every_check_and_incident_has_exactly_the_contract_fields(database):
    """Fake documents use the data model's field names and nothing else."""
    seed.seed(database, NOW, with_history=True)

    for doc in database.checks.find({}):
        assert set(doc) - {"_id"} == CHECK_FIELDS
    for doc in database.incidents.find({}):
        assert set(doc) - {"_id"} == INCIDENT_FIELDS


def test_check_times_are_in_the_past_and_inside_the_ttl(database):
    """Fake checks are never in the future and never old enough to be expired."""
    seed.seed(database, NOW, with_history=True)

    times = [doc["checked_at"] for doc in database.checks.find({})]
    assert max(times) < NOW
    assert max(times) >= NOW - timedelta(minutes=5)
    assert min(times) >= NOW - timedelta(hours=seed.HISTORY_HOURS)
    assert min(times) > NOW - TTL


def test_healthy_monitors_only_have_passing_checks(database):
    """Example and Python.org have all-ok checks and no incidents."""
    seed.seed(database, NOW, with_history=True)

    for name in ("Example", "Python.org"):
        doc = monitor(database, name)
        checks = list(database.checks.find({"monitor_id": doc["_id"]}))
        assert all(
            check["ok"]
            and check["status_code"] == 200
            and check["error"] is None
            and 60 <= check["response_ms"] <= 220
            for check in checks
        )
        assert database.incidents.count_documents({"monitor_id": doc["_id"]}) == 0
        assert doc["consecutive_failures"] == 0
        assert doc["next_check_at"] == NOW


def test_the_always_failing_monitor_has_one_open_incident(database):
    """Every check fails, one incident is open, and the monitor shows the streak."""
    seed.seed(database, NOW, with_history=True)

    doc = monitor(database, "Always failing")
    checks = list(database.checks.find({"monitor_id": doc["_id"]}))
    assert all(
        not check["ok"]
        and check["status_code"] == 503
        and check["error"] == seed.FAILURE_ERROR
        and 120 <= check["response_ms"] <= 400
        for check in checks
    )
    incidents = list(database.incidents.find({"monitor_id": doc["_id"]}))
    assert len(incidents) == 1
    assert incidents[0]["ended_at"] is None
    assert incidents[0]["started_at"] == min(check["checked_at"] for check in checks)
    assert incidents[0]["last_error"] == seed.FAILURE_ERROR
    assert doc["consecutive_failures"] == 288
    assert doc["next_check_at"] == NOW


def test_the_flaky_monitor_had_one_outage_that_has_recovered(database):
    """One closed incident covers a twenty minute outage, and the monitor is ok now."""
    seed.seed(database, NOW, with_history=True)

    doc = monitor(database, "Flaky demo page")
    checks = list(database.checks.find({"monitor_id": doc["_id"]}))
    failing = sorted(check["checked_at"] for check in checks if not check["ok"])
    assert len(failing) == 20
    assert failing[0] == NOW - seed.OUTAGE_AGE
    incidents = list(database.incidents.find({"monitor_id": doc["_id"]}))
    assert len(incidents) == 1
    assert incidents[0]["started_at"] == failing[0]
    assert incidents[0]["ended_at"] == failing[-1] + timedelta(minutes=1)
    assert incidents[0]["last_error"] == seed.FAILURE_ERROR
    assert doc["consecutive_failures"] == 0
    assert doc["next_check_at"] == NOW


def test_incidents_are_counted_in_the_summary(database):
    """The summary reports the two incidents (one closed, one open)."""
    summary = seed.seed(database, NOW, with_history=True)

    assert summary["incidents"] == 2
    assert database.incidents.count_documents({"ended_at": None}) == 1


def test_history_is_the_same_every_time(database):
    """Fake response times are stable for the same inputs."""
    other = mongomock.MongoClient().db
    seed.seed(database, NOW, with_history=True)
    seed.seed(other, NOW, with_history=True)

    def times(db):
        return sorted(
            (doc["checked_at"], doc["response_ms"])
            for doc in db.checks.find({"error": None})
        )

    assert times(database) == times(other)


def test_history_can_be_added_to_an_existing_seed(database):
    """Running with the option after a plain run adds the history once."""
    seed.seed(database, NOW)

    first = seed.seed(database, NOW, with_history=True)
    second = seed.seed(database, NOW, with_history=True)

    assert first["checks"] == 288 * 3 + 1440
    assert first["users"] == 0
    assert first["monitors"] == 0
    assert second["checks"] == 0
    assert second["incidents"] == 0


def test_history_is_skipped_for_a_monitor_that_already_has_checks(database):
    """A monitor with real checks is left alone."""
    seed.seed(database, NOW)
    doc = monitor(database, "Example")
    database.checks.insert_one({"monitor_id": doc["_id"], "ok": True})

    summary = seed.seed(database, NOW, with_history=True)

    assert database.checks.count_documents({"monitor_id": doc["_id"]}) == 1
    assert summary["checks"] == 288 * 2 + 1440


def test_main_seeds_the_database_and_prints_a_summary(database, monkeypatch, capsys):
    """Running the command creates the data and says what it did."""
    monkeypatch.setattr(seed, "connect_database", lambda: database)

    seed.main([])

    out = capsys.readouterr().out
    assert (
        "Created 1 user, 4 monitors, 0 checks and 0 incidents; skipped 0 monitors."
        in out
    )
    assert "Log in as demo." in out
    assert "demo-password-1" not in out
    assert database.monitors.count_documents({}) == 4
    assert check_password_hash(
        database.users.find_one({})["password_hash"], "demo-password-1"
    )


def test_main_second_run_reports_nothing_created(database, monkeypatch, capsys):
    """A second run says that nothing was created."""
    monkeypatch.setattr(seed, "connect_database", lambda: database)
    seed.main(["--with-history"])
    capsys.readouterr()

    seed.main(["--with-history"])

    assert (
        "Created 0 user, 0 monitors, 0 checks and 0 incidents; skipped 0 monitors."
        in capsys.readouterr().out
    )


def test_main_passes_every_option_through(database, monkeypatch, capsys):
    """The history, password and flaky address options reach the seed."""
    monkeypatch.setattr(seed, "connect_database", lambda: database)

    seed.main(
        [
            "--with-history",
            "--password",
            "from the command",
            "--flaky-url",
            "http://h/f",
        ]
    )

    out = capsys.readouterr().out
    assert "4 monitors, 2304 checks and 2 incidents" in out
    assert check_password_hash(
        database.users.find_one({})["password_hash"], "from the command"
    )
    assert monitor(database, "Flaky demo page")["url"] == "http://h/f"
    assert "from the command" not in out


def test_main_rejects_unknown_options(database, monkeypatch):
    """An unknown option stops the command before anything is written."""
    monkeypatch.setattr(seed, "connect_database", lambda: database)

    with pytest.raises(SystemExit):
        seed.main(["--nope"])

    assert database.users.count_documents({}) == 0


def test_running_the_module_as_a_script_seeds_the_database(
    database, monkeypatch, capsys
):
    """python -m app.seed connects to the configured database and seeds it."""
    monkeypatch.setattr("app.main.connect_database", lambda: database)
    monkeypatch.setattr("sys.argv", ["seed"])
    monkeypatch.delitem(sys.modules, "app.seed")

    runpy.run_module("app.seed", run_name="__main__")

    assert "Created 1 user, 4 monitors" in capsys.readouterr().out
    assert database.users.count_documents({}) == 1


def test_history_moves_the_next_check_to_just_after_the_last_fake_check(database):
    """The monitor is due again one interval after its newest fake check."""
    seed.seed(database, NOW - timedelta(hours=2))

    seed.seed(database, NOW, with_history=True)

    assert monitor(database, "Example")["next_check_at"] == NOW
    assert monitor(database, "Flaky demo page")["next_check_at"] == NOW


def test_failed_checks_use_the_workers_wrong_status_message(database):
    """The fake error text matches what the worker records for a wrong status."""
    seed.seed(database, NOW, with_history=True)

    errors = {doc["error"] for doc in database.checks.find({"ok": False})}
    assert errors == {"Expected 200, got 503"}
    assert {doc["last_error"] for doc in database.incidents.find({})} == errors


def test_incidents_from_groups_failing_runs_and_keeps_the_first_error():
    """Two separate outages give two incidents, the last one still open."""
    at = [NOW + timedelta(minutes=minute) for minute in range(6)]
    results = [True, False, False, True, False, False]
    checks = [
        {"ok": ok, "error": None if ok else f"error {index}", "checked_at": when}
        for index, (ok, when) in enumerate(zip(results, at))
    ]

    incidents = seed.incidents_from("m", checks)

    assert incidents == [
        {
            "monitor_id": "m",
            "started_at": at[1],
            "ended_at": at[3],
            "last_error": "error 1",
        },
        {
            "monitor_id": "m",
            "started_at": at[4],
            "ended_at": None,
            "last_error": "error 4",
        },
    ]
    assert not seed.incidents_from("m", [])


def test_one_free_slot_gets_one_monitor_and_only_it_gets_history(database):
    """With one slot left, one starter monitor and its history are added."""
    owner = seed.get_or_create_user(database, "pw", NOW)[0]
    for number in range(4):
        monitor_store.create_monitor(
            database,
            owner,
            {
                "name": f"Own {number}",
                "url": "https://own.example",
                "interval_seconds": 300,
                "expected_status": 200,
            },
            NOW,
        )

    summary = seed.seed(database, NOW, with_history=True)

    assert summary["monitors"] == 1
    assert summary["skipped"] == 3
    assert summary["checks"] == 288
    assert database.checks.count_documents({}) == 288
    assert database.monitors.count_documents({"owner_id": owner}) == 5


def test_a_full_account_gets_no_monitors_and_no_history(database):
    """When the demo user already has five monitors, nothing is added."""
    owner = seed.get_or_create_user(database, "pw", NOW)[0]
    for number in range(5):
        monitor_store.create_monitor(
            database,
            owner,
            {
                "name": f"Own {number}",
                "url": "https://own.example",
                "interval_seconds": 300,
                "expected_status": 200,
            },
            NOW,
        )

    summary = seed.seed(database, NOW, with_history=True)

    assert summary["monitors"] == 0
    assert summary["skipped"] == 4
    assert summary["checks"] == 0
    assert database.checks.count_documents({}) == 0
    assert database.incidents.count_documents({}) == 0


def test_history_is_at_least_a_minute_apart(database):
    """The 5 second demo monitor still gets one fake check a minute."""
    seed.seed(database, NOW, with_history=True)
    flaky = monitor(database, "Flaky demo page")
    assert database.checks.count_documents({"monitor_id": flaky["_id"]}) == 1440
