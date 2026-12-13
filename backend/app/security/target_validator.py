import asyncio
import ipaddress
import socket

from dataclasses import dataclass
from typing import Awaitable, Callable
from urllib.parse import urlsplit


class TargetValidationError(ValueError):
    """Raised when an API target is unsafe or invalid."""


@dataclass(frozen=True)
class ValidatedTarget:
    """A URL whose hostname and resolved addresses passed validation."""

    url: str
    hostname: str
    port: int
    resolved_addresses: tuple[str, ...]


Resolver = Callable[[str, int], Awaitable[list[str]]]


BLOCKED_HOSTNAMES = {
    "localhost",
    "metadata",
    "metadata.google.internal",
    "metadata.azure.internal",
    "instance-data",
}


def _validate_hostname(hostname: str) -> str:
    """Normalize a hostname and reject local or malformed hostnames."""

    normalized = hostname.rstrip(".").lower()

    if not normalized:
        raise TargetValidationError("The target hostname is missing.")

    if normalized in BLOCKED_HOSTNAMES:
        raise TargetValidationError(
            "Localhost and cloud metadata hostnames are not allowed."
        )

    if (
        normalized.endswith(".localhost")
        or normalized.endswith(".local")
        or normalized.endswith(".internal")
    ):
        raise TargetValidationError(
            "Local and internal hostnames are not allowed."
        )

    try:
        return normalized.encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise TargetValidationError(
            "The target hostname is invalid."
        ) from exc


def _validate_ip_address(address: str) -> str:
    """Reject IP addresses that are not globally routable."""

    try:
        parsed = ipaddress.ip_address(address)
    except ValueError as exc:
        raise TargetValidationError(
            "DNS returned an invalid IP address."
        ) from exc

    # Handle IPv4 addresses represented as IPv4-mapped IPv6.
    if isinstance(parsed, ipaddress.IPv6Address):
        if parsed.ipv4_mapped is not None:
            parsed = parsed.ipv4_mapped

    if not parsed.is_global:
        raise TargetValidationError(
            f"Target resolves to a non-public IP address: {address}"
        )

    return str(parsed)


async def resolve_hostname(hostname: str, port: int) -> list[str]:
    """Resolve a hostname using the operating system DNS resolver."""

    try:
        loop = asyncio.get_running_loop()

        results = await loop.getaddrinfo(
            hostname,
            port,
            type=socket.SOCK_STREAM,
        )

    except socket.gaierror as exc:
        raise TargetValidationError(
            "The target hostname could not be resolved."
        ) from exc

    addresses = list(
        dict.fromkeys(
            result[4][0]
            for result in results
        )
    )

    if not addresses:
        raise TargetValidationError(
            "The target hostname did not resolve to any IP addresses."
        )

    return addresses


async def validate_target_url(
    url: str,
    resolver: Resolver | None = None,
) -> ValidatedTarget:
    """
    Validate an HTTPS API base URL and all its resolved IP addresses.

    This function does not send HTTP requests.

    The eventual HTTP transport must also pin and verify the actual
    connection destination to prevent DNS rebinding.
    """

    if not isinstance(url, str) or not url:
        raise TargetValidationError("A target URL is required.")

    if url != url.strip():
        raise TargetValidationError(
            "The target URL must not contain surrounding whitespace."
        )

    if "\\" in url or any(ord(char) < 32 for char in url):
        raise TargetValidationError(
            "The target URL contains invalid characters."
        )

    try:
        parsed = urlsplit(url)

        if parsed.scheme.lower() != "https":
            raise TargetValidationError(
                "Only HTTPS API targets are allowed."
            )

        if not parsed.netloc or not parsed.hostname:
            raise TargetValidationError(
                "The target URL must contain a valid hostname."
            )

        if parsed.username is not None or parsed.password is not None:
            raise TargetValidationError(
                "URLs containing embedded credentials are not allowed."
            )

        if parsed.query or parsed.fragment:
            raise TargetValidationError(
                "The API base URL must not contain a query or fragment."
            )

        port = parsed.port if parsed.port is not None else 443

    except ValueError as exc:
        if isinstance(exc, TargetValidationError):
            raise

        raise TargetValidationError(
            "The target URL is malformed."
        ) from exc

    if not 1 <= port <= 65535:
        raise TargetValidationError(
            "The target URL contains an invalid port."
        )

    hostname = _validate_hostname(parsed.hostname)

    # IP literals do not need DNS resolution.
    try:
        ipaddress.ip_address(hostname)
        is_ip_literal = True
    except ValueError:
        is_ip_literal = False

    if is_ip_literal:
        addresses = [hostname]
    else:
        dns_resolver = resolver or resolve_hostname
        addresses = await dns_resolver(hostname, port)

    if not addresses:
        raise TargetValidationError(
            "The target did not resolve to any IP addresses."
        )

    # Reject the entire target if even one resolved address is unsafe.
    validated_addresses = tuple(
        dict.fromkeys(
            _validate_ip_address(address)
            for address in addresses
        )
    )

    return ValidatedTarget(
        url=url,
        hostname=hostname,
        port=port,
        resolved_addresses=validated_addresses,
    )