import pytest

from app.security.target_validator import (
    TargetValidationError,
    validate_target_url,
)

pytestmark = pytest.mark.anyio


async def public_dns(hostname: str, port: int) -> list[str]:
    return ["93.184.216.34"]


async def private_dns(hostname: str, port: int) -> list[str]:
    return ["192.168.1.10"]


async def mixed_dns(hostname: str, port: int) -> list[str]:
    return [
        "93.184.216.34",
        "10.0.0.5",
    ]


async def empty_dns(hostname: str, port: int) -> list[str]:
    return []


async def test_accepts_valid_https_target():
    result = await validate_target_url(
        "https://api.example.com",
        resolver=public_dns,
    )

    assert result.hostname == "api.example.com"
    assert result.port == 443
    assert result.resolved_addresses == ("93.184.216.34",)


async def test_accepts_custom_https_port():
    result = await validate_target_url(
        "https://api.example.com:8443",
        resolver=public_dns,
    )

    assert result.port == 8443


async def test_normalizes_hostname():
    result = await validate_target_url(
        "https://API.EXAMPLE.COM",
        resolver=public_dns,
    )

    assert result.hostname == "api.example.com"


@pytest.mark.parametrize(
    "url",
    [
        "http://api.example.com",
        "ftp://api.example.com",
        "api.example.com",
    ],
)
async def test_rejects_non_https_urls(url):
    with pytest.raises(TargetValidationError):
        await validate_target_url(url, resolver=public_dns)


@pytest.mark.parametrize(
    "url",
    [
        "",
        "https://",
        "https:///path",
        "https://api.example.com:invalid",
        "https://api.example.com:99999",
    ],
)
async def test_rejects_malformed_urls(url):
    with pytest.raises(TargetValidationError):
        await validate_target_url(url, resolver=public_dns)


@pytest.mark.parametrize(
    "url",
    [
        "https://localhost",
        "https://127.0.0.1",
        "https://[::1]",
        "https://192.168.1.10",
        "https://169.254.169.254",
        "https://api.example.com:0",
    ],
)
async def test_rejects_unsafe_ip_literals(url):
    with pytest.raises(TargetValidationError):
        await validate_target_url(url, resolver=public_dns)


@pytest.mark.parametrize(
    "url",
    [
        "https://localhost",
        "https://service.localhost",
        "https://printer.local",
        "https://metadata.google.internal",
        "https://metadata.azure.internal",
    ],
)
async def test_rejects_local_and_metadata_hostnames(url):
    with pytest.raises(TargetValidationError):
        await validate_target_url(url, resolver=public_dns)


async def test_rejects_private_dns_result():
    with pytest.raises(TargetValidationError):
        await validate_target_url(
            "https://api.example.com",
            resolver=private_dns,
        )


async def test_rejects_mixed_public_and_private_dns_results():
    with pytest.raises(TargetValidationError):
        await validate_target_url(
            "https://api.example.com",
            resolver=mixed_dns,
        )


async def test_rejects_empty_dns_result():
    with pytest.raises(TargetValidationError):
        await validate_target_url(
            "https://api.example.com",
            resolver=empty_dns,
        )


async def test_rejects_embedded_credentials():
    with pytest.raises(TargetValidationError):
        await validate_target_url(
            "https://user:password@api.example.com",
            resolver=public_dns,
        )


async def test_rejects_query_string_in_base_url():
    with pytest.raises(TargetValidationError):
        await validate_target_url(
            "https://api.example.com?admin=true",
            resolver=public_dns,
        )


async def test_rejects_fragment_in_base_url():
    with pytest.raises(TargetValidationError):
        await validate_target_url(
            "https://api.example.com#section",
            resolver=public_dns,
        )


async def test_rejects_surrounding_whitespace():
    with pytest.raises(TargetValidationError):
        await validate_target_url(
            " https://api.example.com ",
            resolver=public_dns,
        )


async def test_preserves_base_path():
    result = await validate_target_url(
        "https://api.example.com/v1",
        resolver=public_dns,
    )

    assert result.url == "https://api.example.com/v1"


async def test_deduplicates_resolved_addresses():
    async def duplicate_dns(hostname: str, port: int) -> list[str]:
        return [
            "93.184.216.34",
            "93.184.216.34",
        ]

    result = await validate_target_url(
        "https://api.example.com",
        resolver=duplicate_dns,
    )

    assert result.resolved_addresses == ("93.184.216.34",)


async def test_does_not_make_http_requests():
    # This validator only resolves DNS and checks the destination.
    # No HTTP client or external API is contacted.
    result = await validate_target_url(
        "https://api.example.com",
        resolver=public_dns,
    )

    assert result.url == "https://api.example.com"