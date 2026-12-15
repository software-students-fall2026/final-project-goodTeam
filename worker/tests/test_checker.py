"""Tests for address validation."""

import socket

import pytest

from app import checker


@pytest.fixture(name="resolve_to")
def resolve_to_fixture(monkeypatch):
    """Return a function that sets the addresses every host resolves to."""
    monkeypatch.delenv("ALLOW_PRIVATE_TARGETS", raising=False)

    def set_addresses(*addresses):
        results = [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, 0))
            for address in addresses
        ]
        monkeypatch.setattr(
            checker.socket, "getaddrinfo", lambda *args, **kwargs: results
        )

    return set_addresses


@pytest.mark.parametrize(
    "address", ["93.184.216.34", "2606:4700:4700::1111", "::ffff:8.8.8.8"]
)
def test_public_address_is_allowed(resolve_to, address):
    """A host with a public address is accepted."""
    resolve_to(address)

    assert checker.is_public_host("example.com") is True


@pytest.mark.parametrize(
    "address",
    [
        "10.0.0.5",
        "172.16.0.1",
        "192.168.1.1",
        "127.0.0.1",
        "169.254.169.254",
        "0.0.0.0",
        "::1",
        "fe80::1",
        "fe80::1%eth0",
        "fd00::1",
        "::ffff:127.0.0.1",
        "::ffff:169.254.169.254",
    ],
)
def test_internal_address_is_blocked(resolve_to, address):
    """Private, loopback and link-local addresses are refused."""
    resolve_to(address)

    assert checker.is_public_host("internal.example") is False


@pytest.mark.parametrize(
    "addresses", [("8.8.8.8", "10.0.0.5"), ("10.0.0.5", "8.8.8.8")]
)
def test_one_internal_address_blocks_the_host(resolve_to, addresses):
    """A host is refused when only some of its addresses are public."""
    resolve_to(*addresses)

    assert checker.is_public_host("mixed.example") is False


def test_host_without_addresses_is_blocked(resolve_to):
    """An empty lookup result is not treated as public."""
    resolve_to()

    assert checker.is_public_host("empty.example") is False


def test_requested_host_is_resolved(resolve_to, monkeypatch):
    """The lookup uses the host that was passed in."""
    resolve_to("8.8.8.8")
    hosts = []
    fake = checker.socket.getaddrinfo

    def record(host, *args, **kwargs):
        hosts.append(host)
        return fake(host, *args, **kwargs)

    monkeypatch.setattr(checker.socket, "getaddrinfo", record)
    checker.is_public_host("example.com")

    assert hosts == ["example.com"]


def test_dns_failure_is_raised(resolve_to, monkeypatch):
    """A failed lookup is raised so the caller can report it separately."""
    resolve_to()

    def fail(*args, **kwargs):
        raise socket.gaierror("unknown host")

    monkeypatch.setattr(checker.socket, "getaddrinfo", fail)

    with pytest.raises(socket.gaierror):
        checker.is_public_host("missing.example")


@pytest.mark.parametrize("value", ["true", "TRUE", " true "])
def test_flag_allows_internal_addresses(resolve_to, monkeypatch, value):
    """ALLOW_PRIVATE_TARGETS=true turns the validation off."""
    resolve_to("127.0.0.1")
    monkeypatch.setenv("ALLOW_PRIVATE_TARGETS", value)

    assert checker.is_public_host("localhost") is True


@pytest.mark.parametrize("value", ["false", "", "1", "yes"])
def test_other_flag_values_keep_validation_on(resolve_to, monkeypatch, value):
    """Any value other than true leaves the validation on."""
    resolve_to("127.0.0.1")
    monkeypatch.setenv("ALLOW_PRIVATE_TARGETS", value)

    assert checker.is_public_host("localhost") is False
