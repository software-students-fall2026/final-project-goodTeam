"""Tests for the monitor form validation."""

import pytest

from app.monitor_form import validate_monitor_form

VALID_FORM = {
    "name": "Example",
    "url": "https://example.com",
    "interval_seconds": "300",
    "expected_status": "200",
}


def form_with(**changes):
    """Return a copy of the valid form with some fields changed."""
    form = dict(VALID_FORM)
    form.update(changes)
    return form


def test_valid_form_is_cleaned():
    """A valid form gives ints, trimmed text and no errors."""
    cleaned, errors = validate_monitor_form(
        form_with(
            name="  Example  ", url=" https://example.com/ ", interval_seconds=" 60 "
        )
    )

    assert not errors
    assert cleaned == {
        "name": "Example",
        "url": "https://example.com/",
        "interval_seconds": 60,
        "expected_status": 200,
    }


@pytest.mark.parametrize("name", ["a", "x" * 50])
def test_name_length_limits_accepted(name):
    """Names of 1 and 50 characters are accepted."""
    cleaned, errors = validate_monitor_form(form_with(name=name))

    assert "name" not in errors
    assert cleaned["name"] == name


@pytest.mark.parametrize("name", ["", "   ", "x" * 51])
def test_bad_name_rejected(name):
    """Blank names and names over 50 characters are rejected."""
    _, errors = validate_monitor_form(form_with(name=name))

    assert "name" in errors


def test_missing_name_rejected():
    """A form without a name field is rejected."""
    form = form_with()
    del form["name"]

    _, errors = validate_monitor_form(form)

    assert "name" in errors


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com",
        "https://example.com",
        "HTTPS://example.com",
        "https://example.com:8080/status?full=1",
        "http://localhost",
    ],
)
def test_good_url_accepted(url):
    """http and https URLs with a host are accepted."""
    cleaned, errors = validate_monitor_form(form_with(url=url))

    assert "url" not in errors
    assert cleaned["url"] == url


@pytest.mark.parametrize(
    "url",
    [
        "",
        "example.com",
        "ftp://example.com",
        "javascript:alert(1)",
        "https://",
        "http:///path",
        "http://[::1",
    ],
)
def test_bad_url_rejected(url):
    """Blank URLs, other schemes, missing hosts and malformed URLs are rejected."""
    _, errors = validate_monitor_form(form_with(url=url))

    assert "url" in errors


@pytest.mark.parametrize("interval", ["5", "10", "60", "300", "900"])
def test_allowed_interval_accepted(interval):
    """The allowed intervals are accepted as ints."""
    cleaned, errors = validate_monitor_form(form_with(interval_seconds=interval))

    assert "interval_seconds" not in errors
    assert cleaned["interval_seconds"] == int(interval)


@pytest.mark.parametrize("interval", ["0", "1", "7", "120", "-60", "60.0", "abc", ""])
def test_bad_interval_rejected(interval):
    """Other numbers, non-numbers and blanks are rejected."""
    _, errors = validate_monitor_form(form_with(interval_seconds=interval))

    assert "interval_seconds" in errors


@pytest.mark.parametrize("status", ["100", "404", "599"])
def test_status_in_range_accepted(status):
    """Status codes from 100 to 599 are accepted as ints."""
    cleaned, errors = validate_monitor_form(form_with(expected_status=status))

    assert "expected_status" not in errors
    assert cleaned["expected_status"] == int(status)


@pytest.mark.parametrize("status", ["99", "600", "abc", "200.5"])
def test_bad_status_rejected(status):
    """Status codes outside 100 to 599 and non-numbers are rejected."""
    _, errors = validate_monitor_form(form_with(expected_status=status))

    assert "expected_status" in errors


@pytest.mark.parametrize("status", ["", "   ", None])
def test_blank_status_defaults_to_200(status):
    """A blank or missing expected status becomes 200."""
    cleaned, errors = validate_monitor_form(form_with(expected_status=status))

    assert "expected_status" not in errors
    assert cleaned["expected_status"] == 200


def test_every_bad_field_reported():
    """All invalid fields are reported together."""
    _, errors = validate_monitor_form(
        {"name": "", "url": "ftp://x", "interval_seconds": "7", "expected_status": "1"}
    )

    assert set(errors) == {"name", "url", "interval_seconds", "expected_status"}
    assert all(isinstance(message, str) and message for message in errors.values())
