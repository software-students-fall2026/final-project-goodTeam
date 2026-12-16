"""Pure functions that turn monitors, checks and incidents into display values."""

from decimal import ROUND_HALF_UP, Decimal

from app import common

UNITS = (("d", 86400), ("h", 3600), ("m", 60), ("s", 1))


def divide_half_up(numerator, denominator, places):
    """Return numerator / denominator rounded to the given decimal places, halves up."""
    quotient = Decimal(numerator) / Decimal(denominator)
    return quotient.quantize(Decimal(10) ** -places, rounding=ROUND_HALF_UP)


def monitor_status(monitor, latest_check, open_incident):
    """Return the status name for a monitor from its latest check and open incident."""
    if monitor.get("paused"):
        return "paused"
    if open_incident is not None:
        return "down"
    if latest_check is None:
        return "pending"
    return "up" if latest_check.get("ok") else "warning"


def uptime_percent(checks):
    """Return the share of successful checks as a percentage, or None with no checks."""
    if not checks:
        return None
    successful = sum(1 for check in checks if check.get("ok"))
    return float(divide_half_up(100 * successful, len(checks), 1))


def average_response(checks):
    """Return the mean response time in whole ms of successful checks, or None."""
    times = [
        check["response_ms"]
        for check in checks
        if check.get("ok") and check.get("response_ms") is not None
    ]
    if not times:
        return None
    return int(divide_half_up(sum(times), len(times), 0))


def format_duration(start, end, now=None):
    """Return a duration such as "4m 12s", measured up to now when end is None."""
    if end is None:
        end = now if now is not None else common.utcnow()
    seconds = max(0, int((end - start).total_seconds()))
    for index, (label, size) in enumerate(UNITS[:-1]):
        if seconds >= size:
            first = f"{seconds // size}{label}"
            next_label, next_size = UNITS[index + 1]
            second = seconds % size // next_size
            return f"{first} {second}{next_label}" if second else first
    return f"{seconds}s"
