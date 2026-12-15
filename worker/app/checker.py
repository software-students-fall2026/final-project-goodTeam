"""Checks one monitored address."""

import ipaddress
import os
import socket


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
