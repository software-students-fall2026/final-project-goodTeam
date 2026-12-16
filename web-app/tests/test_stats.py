"""Tests for the stats functions."""

from datetime import datetime, timedelta

import pytest

from app import common, stats

NOW = datetime(2026, 12, 15, 12, 0, 0)
ACTIVE = {"paused": False}
PAUSED = {"paused": True}
INCIDENT = {"started_at": NOW, "ended_at": None, "last_error": "timeout"}


def check(ok, response_ms=100):
    """Return a check document with the given result."""
    return {"ok": ok, "response_ms": response_ms, "checked_at": NOW}


def test_status_paused():
    """A paused monitor is paused whatever its checks say."""
    assert stats.monitor_status(PAUSED, check(True), None) == "paused"
    assert stats.monitor_status(PAUSED, check(False), INCIDENT) == "paused"
    assert stats.monitor_status(PAUSED, None, None) == "paused"


def test_status_down_with_open_incident():
    """An open incident means down, even if the latest check succeeded."""
    assert stats.monitor_status(ACTIVE, check(False), INCIDENT) == "down"
    assert stats.monitor_status(ACTIVE, check(True), INCIDENT) == "down"


def test_status_down_without_checks():
    """An open incident means down even when there is no latest check."""
    assert stats.monitor_status(ACTIVE, None, INCIDENT) == "down"


def test_status_pending_without_checks():
    """A monitor with no checks yet is pending."""
    assert stats.monitor_status(ACTIVE, None, None) == "pending"


def test_status_pending_without_paused_field():
    """A monitor document missing the paused field counts as active."""
    assert stats.monitor_status({}, None, None) == "pending"


def test_status_up():
    """A successful latest check with no incident is up."""
    assert stats.monitor_status(ACTIVE, check(True), None) == "up"


def test_status_warning():
    """A failed latest check with no incident yet is a warning."""
    assert stats.monitor_status(ACTIVE, check(False, None), None) == "warning"


def test_status_warning_with_response_time():
    """A failed check that still has a response time, such as a 500, is a warning."""
    assert stats.monitor_status(ACTIVE, check(False, 250), None) == "warning"


def test_uptime_without_checks():
    """No checks give no uptime."""
    assert stats.uptime_percent([]) is None


def test_uptime_all_ok():
    """All successful checks give 100 percent."""
    assert stats.uptime_percent([check(True), check(True)]) == 100.0


def test_uptime_some_failed():
    """Uptime is the share of successful checks, rounded to one decimal."""
    assert stats.uptime_percent([check(True), check(True), check(False)]) == 66.7
    assert stats.uptime_percent([check(True), check(False), check(False)]) == 33.3


@pytest.mark.parametrize("successful, percent", [(1, 6.3), (3, 18.8), (5, 31.3)])
def test_uptime_rounds_halves_up(successful, percent):
    """Uptime exactly halfway between tenths rounds up."""
    checks = [check(True)] * successful + [check(False)] * (16 - successful)
    assert stats.uptime_percent(checks) == percent


def test_uptime_all_failed():
    """All failed checks give 0 percent."""
    assert stats.uptime_percent([check(False), check(False)]) == 0.0


def test_average_without_checks():
    """No checks give no average."""
    assert stats.average_response([]) is None


def test_average_ignores_failed_checks():
    """Failed checks do not count, even when they have a response time."""
    checks = [check(True, 100), check(True, 300), check(False, 10000)]
    assert stats.average_response(checks) == 200


def test_average_ignores_missing_response_time():
    """Checks without a response time do not count."""
    checks = [check(True, 120), check(True, None), check(False, None)]
    assert stats.average_response(checks) == 120


def test_average_all_failed():
    """All failed checks give no average."""
    assert stats.average_response([check(False, 500), check(False, None)]) is None


def test_average_is_rounded_integer():
    """The average is rounded to whole milliseconds."""
    result = stats.average_response(
        [check(True, 100), check(True, 102), check(True, 102)]
    )
    assert result == 101
    assert isinstance(result, int)


def test_average_rounds_up_above_half():
    """An average above a half rounds up rather than being cut off."""
    checks = [check(True, 100), check(True, 101), check(True, 101)]
    assert stats.average_response(checks) == 101


@pytest.mark.parametrize("times, average", [((100, 101), 101), ((101, 102), 102)])
def test_average_rounds_halves_up(times, average):
    """An average exactly halfway between milliseconds rounds up."""
    result = stats.average_response([check(True, ms) for ms in times])
    assert result == average
    assert isinstance(result, int)


def test_average_counts_zero_response_time():
    """A successful check that took 0 ms still counts."""
    assert stats.average_response([check(True, 0), check(True, 100)]) == 50


@pytest.mark.parametrize(
    "length, text",
    [
        (timedelta(0), "0s"),
        (timedelta(seconds=42), "42s"),
        (timedelta(seconds=42, microseconds=900000), "42s"),
        (timedelta(seconds=59), "59s"),
        (timedelta(seconds=60), "1m"),
        (timedelta(hours=1), "1h"),
        (timedelta(days=1), "1d"),
        (timedelta(minutes=4, seconds=12), "4m 12s"),
        (timedelta(minutes=5), "5m"),
        (timedelta(hours=3, minutes=5, seconds=30), "3h 5m"),
        (timedelta(hours=3, seconds=59), "3h"),
        (timedelta(days=2, hours=4, minutes=10), "2d 4h"),
        (timedelta(days=2, minutes=10), "2d"),
    ],
)
def test_format_duration(length, text):
    """Durations show their two largest units, dropping a zero second unit."""
    assert stats.format_duration(NOW, NOW + length) == text


def test_format_duration_end_before_start():
    """An end before the start counts as zero."""
    assert stats.format_duration(NOW, NOW - timedelta(seconds=5)) == "0s"


def test_format_duration_open_incident_with_now():
    """An open incident is measured up to the given now."""
    later = NOW + timedelta(minutes=7, seconds=3)
    assert stats.format_duration(NOW, None, now=later) == "7m 3s"


def test_format_duration_open_incident_uses_utcnow(monkeypatch):
    """An open incident without now is measured up to the current UTC time."""
    monkeypatch.setattr(common, "utcnow", lambda: NOW + timedelta(hours=1))
    assert stats.format_duration(NOW, None) == "1h"


def test_format_duration_end_wins_over_now():
    """A closed incident ignores now."""
    end = NOW + timedelta(seconds=30)
    later = NOW + timedelta(days=1)
    assert stats.format_duration(NOW, end, now=later) == "30s"
