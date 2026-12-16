"""Validation for the add and edit monitor form."""

from urllib.parse import urlsplit

NAME_MAX_LENGTH = 50
ALLOWED_INTERVALS = (5, 10, 60, 300, 900)
DEFAULT_EXPECTED_STATUS = 200
MIN_STATUS = 100
MAX_STATUS = 599


def _text(form, key):
    """Return the form value for key with surrounding spaces removed."""
    return (form.get(key) or "").strip()


def _parse_int(text):
    """Return text as an int, or None if it is not a whole number."""
    try:
        return int(text)
    except ValueError:
        return None


def _clean_name(text):
    """Return the cleaned name and an error message or None."""
    if not text:
        return text, "Name is required."
    if len(text) > NAME_MAX_LENGTH:
        return text, f"Name must be at most {NAME_MAX_LENGTH} characters."
    return text, None


def _clean_url(text):
    """Return the cleaned URL and an error message or None."""
    if not text:
        return text, "URL is required."
    try:
        parts = urlsplit(text)
    except ValueError:
        return text, "URL is not valid."
    if parts.scheme.lower() not in ("http", "https"):
        return text, "URL must start with http:// or https://."
    if not parts.hostname:
        return text, "URL must include a host."
    return text, None


def _clean_interval(text):
    """Return the interval in seconds and an error message or None."""
    value = _parse_int(text)
    if value not in ALLOWED_INTERVALS:
        return value, "Interval must be 5 or 10 seconds, or 1, 5 or 15 minutes."
    return value, None


def _clean_status(text):
    """Return the expected status code and an error message or None."""
    if not text:
        return DEFAULT_EXPECTED_STATUS, None
    value = _parse_int(text)
    if value is None or not MIN_STATUS <= value <= MAX_STATUS:
        return value, f"Expected status must be from {MIN_STATUS} to {MAX_STATUS}."
    return value, None


def validate_monitor_form(form):
    """Check a monitor form and return (cleaned values, errors by field)."""
    cleaners = {
        "name": _clean_name,
        "url": _clean_url,
        "interval_seconds": _clean_interval,
        "expected_status": _clean_status,
    }
    cleaned = {}
    errors = {}
    for field, clean in cleaners.items():
        cleaned[field], error = clean(_text(form, field))
        if error:
            errors[field] = error
    return cleaned, errors
