"""Checks one monitored address."""

import ipaddress
import os
import socket
import time
from urllib.parse import urljoin, urlsplit

import requests

MAX_REDIRECTS = 3
HEADERS = {"User-Agent": "PulseCheck/1.0"}
DEMO_TARGET = ("http", "web-app", 5000, "/demo/flaky")


class BlockedAddressError(Exception):
    """Raised when a host resolves to an address the worker must not reach."""


ERROR_MESSAGES = (
    (BlockedAddressError, "Blocked address"),
    (socket.gaierror, "DNS failure"),
    (requests.Timeout, "Timeout"),
    (requests.exceptions.SSLError, "SSL error"),
    (requests.TooManyRedirects, "Too many redirects"),
    (ValueError, "Invalid address"),
    (OSError, "Connection failed"),
)


def private_targets_allowed():
    """Return whether ALLOW_PRIVATE_TARGETS turns address validation off."""
    return os.environ.get("ALLOW_PRIVATE_TARGETS", "").strip().lower() == "true"


def is_public_host(host):
    """Return whether every address of a host is public; raise if DNS fails."""
    if private_targets_allowed():
        return True
    results = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    addresses = [ipaddress.ip_address(result[4][0]) for result in results]
    return bool(addresses) and all(address.is_global for address in addresses)


def is_demo_target(parts):
    """Return whether a split URL is exactly the demo page of the web app."""
    return (
        (parts.scheme, parts.hostname, parts.port, parts.path) == DEMO_TARGET
        and not parts.username
        and not parts.query
        and not parts.fragment
    )


def validated_url(url):
    """Return the URL exactly as requests will use it, or raise if not allowed."""
    prepared = requests.Request("GET", url).prepare().url
    parts = urlsplit(prepared)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise requests.exceptions.InvalidURL("not a web address")
    if not is_demo_target(parts) and not is_public_host(parts.hostname):
        raise BlockedAddressError
    return prepared


def fetch_status(url, timeout):
    """Follow redirects, validating each hop, and return the final status code."""
    deadline = time.monotonic() + timeout
    for _ in range(MAX_REDIRECTS + 1):
        url = validated_url(url)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise requests.Timeout
        with requests.get(
            url,
            headers=HEADERS,
            timeout=remaining,
            stream=True,
            allow_redirects=False,
        ) as response:
            if not response.is_redirect:
                return response.status_code
            url = urljoin(url, response.headers["Location"])
    raise requests.TooManyRedirects


def describe_error(error):
    """Return the short message shown for a failed request."""
    return next(text for kind, text in ERROR_MESSAGES if isinstance(error, kind))


def check_url(url, expected_status, timeout=10):
    """Check a URL once and return the result; failures are never raised."""
    started = time.monotonic()
    try:
        status_code = fetch_status(url, timeout)
    except (BlockedAddressError, ValueError, OSError) as error:
        return {
            "ok": False,
            "status_code": None,
            "response_ms": None,
            "error": describe_error(error),
        }
    ok = status_code == expected_status
    return {
        "ok": ok,
        "status_code": status_code,
        "response_ms": round((time.monotonic() - started) * 1000),
        "error": None if ok else f"Expected {expected_status}, got {status_code}",
    }
