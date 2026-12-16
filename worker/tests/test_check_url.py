"""Tests for the HTTP check."""

import socket
from types import SimpleNamespace

import pytest
import requests

from app import checker

PRIVATE_HOSTS = {
    "internal.example": "10.0.0.5",
    "127.0.0.1": "127.0.0.1",
    "web-app": "172.18.0.3",
    "mongodb": "172.18.0.2",
}
DEMO_URL = "http://web-app:5000/demo/flaky"


def make_response(status, location=None):
    """Return a real response object with a status and optional redirect."""
    response = requests.Response()
    response.status_code = status
    if location is not None:
        response.headers["Location"] = location
    return response


@pytest.fixture(name="web")
def web_fixture(monkeypatch):
    """Replace DNS, HTTP and the clock with controllable fakes."""
    fake = SimpleNamespace(pages={}, calls=[], closed=[], now=100.0, delay=0.25)

    def resolve(host, *_args, **_kwargs):
        if host == "missing.example":
            raise socket.gaierror("unknown host")
        address = PRIVATE_HOSTS.get(host, "93.184.216.34")
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, 0))]

    def get(url, **kwargs):
        fake.calls.append((url, kwargs))
        fake.now += fake.delay
        page = fake.pages[url]
        if isinstance(page, Exception):
            raise page
        response = make_response(*page)
        response.close = lambda: fake.closed.append(url)
        return response

    monkeypatch.delenv("ALLOW_PRIVATE_TARGETS", raising=False)
    monkeypatch.setattr(checker.socket, "getaddrinfo", resolve)
    monkeypatch.setattr(checker.requests, "get", get)
    monkeypatch.setattr(checker, "time", SimpleNamespace(monotonic=lambda: fake.now))
    return fake


def failure(error):
    """Return the result expected when no final response was received."""
    return {"ok": False, "status_code": None, "response_ms": None, "error": error}


def test_expected_status_is_ok(web):
    """The expected status gives a successful, timed result."""
    web.pages["http://site.example/"] = (200,)

    assert checker.check_url("http://site.example/", 200) == {
        "ok": True,
        "status_code": 200,
        "response_ms": 250,
        "error": None,
    }


def test_request_options(web):
    """The body is not downloaded, redirects are manual and we identify ourselves."""
    web.pages["http://site.example/"] = (200,)

    checker.check_url("http://site.example/", 200)

    assert web.calls[0][1] == {
        "headers": {"User-Agent": "PulseCheck/1.0"},
        "timeout": 10,
        "stream": True,
        "allow_redirects": False,
    }
    assert web.closed == ["http://site.example/"]


def test_wrong_status_fails(web):
    """Another status fails but keeps the status and time."""
    web.pages["http://site.example/"] = (503,)

    assert checker.check_url("http://site.example/", 200) == {
        "ok": False,
        "status_code": 503,
        "response_ms": 250,
        "error": "Expected 200, got 503",
    }


def test_expected_error_status_is_ok(web):
    """A monitor may expect a status other than 200."""
    web.pages["http://site.example/"] = (404,)

    assert checker.check_url("http://site.example/", 404)["ok"] is True


@pytest.mark.parametrize(
    "error, message",
    [
        (requests.ConnectTimeout(), "Timeout"),
        (requests.ReadTimeout(), "Timeout"),
        (requests.exceptions.SSLError(), "SSL error"),
        (requests.ConnectionError(), "Connection failed"),
        (requests.RequestException(), "Connection failed"),
    ],
)
def test_request_errors_are_reported(web, error, message):
    """Errors while connecting become a short message."""
    web.pages["https://site.example/"] = error

    assert checker.check_url("https://site.example/", 200) == failure(message)


@pytest.mark.parametrize(
    "url, message",
    [
        ("http://missing.example/", "DNS failure"),
        ("http://internal.example/", "Blocked address"),
        ("http://127.0.0.1\\@site.example/", "Blocked address"),
        ("ftp://site.example/", "Invalid address"),
        ("site.example", "Invalid address"),
        ("http://", "Invalid address"),
        ("http://[broken/", "Invalid address"),
        ("", "Invalid address"),
    ],
)
def test_bad_address_is_never_requested(web, url, message):
    """Unresolvable, internal and malformed addresses are refused up front."""
    assert checker.check_url(url, 200) == failure(message)
    assert not web.calls


def test_redirects_are_followed(web):
    """Three redirects, absolute or relative, lead to the final status."""
    web.pages = {
        "http://site.example/": (301, "https://site.example/a"),
        "https://site.example/a": (302, "/b"),
        "https://site.example/b": (307, "c"),
        "https://site.example/c": (200,),
    }

    result = checker.check_url("http://site.example/", 200)

    assert (result["ok"], result["response_ms"]) == (True, 1000)
    assert web.closed == list(web.pages)


def test_redirect_loop_fails(web):
    """A fourth redirect ends the check."""
    web.pages["http://site.example/"] = (302, "/")

    result = checker.check_url("http://site.example/", 200)

    assert result == failure("Too many redirects")
    assert len(web.calls) == 4


@pytest.mark.parametrize(
    "location, message",
    [
        ("http://internal.example/", "Blocked address"),
        ("//127.0.0.1/", "Blocked address"),
        ("http://missing.example/", "DNS failure"),
        ("file:///etc/passwd", "Invalid address"),
    ],
)
def test_bad_redirect_target_is_never_requested(web, location, message):
    """Every redirect target is validated before it is requested."""
    web.pages["http://site.example/"] = (302, location)

    assert checker.check_url("http://site.example/", 200) == failure(message)
    assert len(web.calls) == 1


def test_redirects_share_one_timeout(web):
    """Each hop gets only the time left, and the check stops when it runs out."""
    web.delay = 6
    web.pages["http://site.example/"] = (302, "/")

    assert checker.check_url("http://site.example/", 200) == failure("Timeout")
    assert [options["timeout"] for _, options in web.calls] == [10, 4]


def test_flag_allows_internal_target(web, monkeypatch):
    """ALLOW_PRIVATE_TARGETS=true lets a local address be checked."""
    monkeypatch.setenv("ALLOW_PRIVATE_TARGETS", "true")
    web.pages["http://127.0.0.1/"] = (200,)

    assert checker.check_url("http://127.0.0.1/", 200)["ok"] is True


def test_demo_page_is_checked_without_the_flag(web):
    """The web app's own demo page is the one private address that is allowed."""
    web.pages[DEMO_URL] = (503,)

    result = checker.check_url(DEMO_URL, 200)

    assert result["status_code"] == 503
    assert [url for url, _ in web.calls] == [DEMO_URL]


@pytest.mark.parametrize(
    "url",
    [
        "http://web-app:5000/",
        "http://web-app:5000/dashboard",
        "http://web-app:5000/demo/flaky/",
        "http://web-app:5000/demo/flaky?next=/",
        "http://web-app:5000/demo/flaky#top",
        "http://user@web-app:5000/demo/flaky",
        "http://web-app:5001/demo/flaky",
        "http://web-app/demo/flaky",
        "https://web-app:5000/demo/flaky",
        "http://mongodb:27017/demo/flaky",
        "http://internal.example:5000/demo/flaky",
    ],
)
def test_other_internal_addresses_stay_blocked(web, url):
    """Only the exact demo address is exempt; near misses are never requested."""
    assert checker.check_url(url, 200) == failure("Blocked address")
    assert not web.calls


def test_demo_page_cannot_redirect_inside(web):
    """A redirect from the demo page to an internal address is still refused."""
    web.pages[DEMO_URL] = (302, "http://internal.example/")

    assert checker.check_url(DEMO_URL, 200) == failure("Blocked address")
    assert len(web.calls) == 1
