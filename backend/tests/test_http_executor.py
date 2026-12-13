import httpx
import pytest

from app.services.http_executor import (
    HttpExecutionService,
    HttpExecutionTimeoutError,
    InvalidOperationPathError,
    ResponseTooLargeError,
    UnsupportedMethodError,
    build_operation_url,
)
from app.security.target_validator import ValidatedTarget


@pytest.fixture
def target():
    return ValidatedTarget(
        url="https://api.example.com/v1",
        hostname="api.example.com",
        port=443,
        resolved_addresses=("93.184.216.34",),
    )


def create_service(handler, max_bytes=1_048_576, timeout=5.0):
    return HttpExecutionService(
        timeout_seconds=timeout,
        max_response_bytes=max_bytes,
        transport_factory=lambda target: httpx.MockTransport(handler),
    )


@pytest.mark.anyio
async def test_successful_get_request(target):
    async def handler(request):
        assert request.method == "GET"
        assert request.url.path == "/v1/users"
        assert request.url.params["limit"] == "10"

        return httpx.Response(
            200,
            json={"users": []},
        )

    service = create_service(handler)

    result = await service._execute(
        target=target,
        method="GET",
        path="/users",
        query_params={"limit": 10},
    )

    assert result.status_code == 200
    assert result.method == "GET"
    assert result.body == b'{"users":[]}'


@pytest.mark.anyio
async def test_successful_head_request(target):
    async def handler(request):
        assert request.method == "HEAD"
        return httpx.Response(200, headers={"content-type": "application/json"})

    service = create_service(handler)

    result = await service._execute(
        target=target,
        method="HEAD",
        path="/users",
    )

    assert result.status_code == 200
    assert result.body == b""


@pytest.mark.anyio
async def test_post_request_is_rejected(target):
    service = create_service(lambda request: httpx.Response(200))

    with pytest.raises(UnsupportedMethodError):
        await service._execute(
            target=target,
            method="POST",
            path="/users",
        )


@pytest.mark.anyio
async def test_response_size_limit_is_enforced(target):
    async def handler(request):
        return httpx.Response(
            200,
            content=b"x" * 11,
        )

    service = create_service(
        handler,
        max_bytes=10,
    )

    with pytest.raises(ResponseTooLargeError):
        await service._execute(
            target=target,
            method="GET",
            path="/large",
        )


@pytest.mark.anyio
async def test_redirects_are_not_followed(target):
    request_count = 0

    async def handler(request):
        nonlocal request_count
        request_count += 1

        return httpx.Response(
            302,
            headers={"location": "https://other.example.com/"},
        )

    service = create_service(handler)

    result = await service._execute(
        target=target,
        method="GET",
        path="/redirect",
    )

    assert result.status_code == 302
    assert request_count == 1


@pytest.mark.anyio
async def test_timeout_is_converted(target):
    async def handler(request):
        raise httpx.ReadTimeout("Simulated timeout")

    service = create_service(
        handler,
        timeout=0.1,
    )

    with pytest.raises(HttpExecutionTimeoutError):
        await service._execute(
            target=target,
            method="GET",
            path="/slow",
        )


@pytest.mark.anyio
async def test_invalid_paths_are_rejected(target):
    service = create_service(lambda request: httpx.Response(200))

    invalid_paths = [
        "//attacker.example.com/path",
        "https://attacker.example.com/path",
        "/../admin",
        "/%2e%2e/admin",
        "/users?admin=true",
        "/users#fragment",
        "/users\\admin",
        "/%252e%252e/admin",
        "/%25252e%25252e/admin",
        "/users/%5cadmin",
        "/users/%ZZ",
    ]

    for path in invalid_paths:
        with pytest.raises(InvalidOperationPathError):
            await service._execute(
                target=target,
                method="GET",
                path=path,
            )


def test_build_operation_url_preserves_base_path(target):
    from app.services.http_executor import build_operation_url

    assert build_operation_url(target, "/users") == ("https://api.example.com/v1/users")


def test_build_operation_url_preserves_custom_https_port():
    custom_target = ValidatedTarget(
        url="https://api.example.com:8443/v1",
        hostname="api.example.com",
        port=8443,
        resolved_addresses=("93.184.216.34",),
    )

    result = build_operation_url(custom_target, "/health")

    assert result == "https://api.example.com:8443/v1/health"
