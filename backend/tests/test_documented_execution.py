import httpx
import pytest

from app.schemas.openapi import (
    OpenAPIParameter,
    OpenAPIOperation,
    OpenAPIServer,
    ParsedOpenAPISpec,
)
from app.security.target_validator import ValidatedTarget
from app.services.http_executor import (
    HttpExecutionService,
    ServerTargetMismatchError,
)
from app.services.operation_validator import (
    InvalidQueryParametersError,
    UndocumentedOperationError,
)


@pytest.fixture
def target():
    return ValidatedTarget(
        url="https://api.example.com/v1",
        hostname="api.example.com",
        port=443,
        resolved_addresses=("93.184.216.34",),
    )


@pytest.fixture
def spec():
    return ParsedOpenAPISpec(
        title="Example API",
        version="1.0.0",
        openapi_version="3.0.3",
        base_url="https://api.example.com/v1",
        servers=[
            OpenAPIServer(url="https://api.example.com/v1"),
        ],
        operations=[
            OpenAPIOperation(
                path="/users",
                method="GET",
                parameters=[
                    OpenAPIParameter(
                        name="limit",
                        location="query",
                        required=True,
                        schema_type="integer",
                    ),
                    OpenAPIParameter(
                        name="status",
                        location="query",
                        required=False,
                        schema_type="string",
                        enum=["active", "inactive"],
                    ),
                    OpenAPIParameter(
                        name="verified",
                        location="query",
                        required=False,
                        schema_type="boolean",
                    ),
                ],
            )
        ],
    )


@pytest.mark.anyio
async def test_executes_documented_operation(target, spec):
    async def handler(request):
        assert request.method == "GET"
        assert request.url.path == "/v1/users"
        assert request.url.params["limit"] == "10"
        assert request.url.params["status"] == "active"
        assert request.url.params["verified"] == "true"
        return httpx.Response(200, json={"users": []})

    service = HttpExecutionService(
        transport_factory=lambda _: httpx.MockTransport(handler)
    )

    result = await service.execute(
        target=target,
        spec=spec,
        method="GET",
        path="/users",
        query_params={
            "limit": 10,
            "status": "active",
            "verified": True,
        },
    )

    assert result.status_code == 200


@pytest.mark.anyio
async def test_rejects_undocumented_path(target, spec):
    service = HttpExecutionService(
        transport_factory=lambda _: httpx.MockTransport(
            lambda request: httpx.Response(200)
        )
    )

    with pytest.raises(UndocumentedOperationError):
        await service.execute(
            target=target,
            spec=spec,
            method="GET",
            path="/admin",
        )


@pytest.mark.anyio
async def test_rejects_undocumented_method(target, spec):
    service = HttpExecutionService(
        transport_factory=lambda _: httpx.MockTransport(
            lambda request: httpx.Response(200)
        )
    )

    with pytest.raises(UndocumentedOperationError):
        await service.execute(
            target=target,
            spec=spec,
            method="POST",
            path="/users",
        )


@pytest.mark.anyio
async def test_rejects_undocumented_query_parameter(target, spec):
    service = HttpExecutionService(
        transport_factory=lambda _: httpx.MockTransport(
            lambda request: httpx.Response(200)
        )
    )

    with pytest.raises(InvalidQueryParametersError):
        await service.execute(
            target=target,
            spec=spec,
            method="GET",
            path="/users",
            query_params={"limit": 10, "admin": True},
        )


@pytest.mark.anyio
async def test_rejects_missing_required_query_parameter(target, spec):
    service = HttpExecutionService(
        transport_factory=lambda _: httpx.MockTransport(
            lambda request: httpx.Response(200)
        )
    )

    with pytest.raises(InvalidQueryParametersError):
        await service.execute(
            target=target,
            spec=spec,
            method="GET",
            path="/users",
        )


@pytest.mark.anyio
async def test_rejects_wrong_query_parameter_type(target, spec):
    service = HttpExecutionService(
        transport_factory=lambda _: httpx.MockTransport(
            lambda request: httpx.Response(200)
        )
    )

    with pytest.raises(InvalidQueryParametersError):
        await service.execute(
            target=target,
            spec=spec,
            method="GET",
            path="/users",
            query_params={"limit": "ten"},
        )


@pytest.mark.anyio
async def test_rejects_query_parameter_outside_enum(target, spec):
    service = HttpExecutionService(
        transport_factory=lambda _: httpx.MockTransport(
            lambda request: httpx.Response(200)
        )
    )

    with pytest.raises(InvalidQueryParametersError):
        await service.execute(
            target=target,
            spec=spec,
            method="GET",
            path="/users",
            query_params={"limit": 10, "status": "administrator"},
        )


@pytest.mark.anyio
async def test_rejects_boolean_as_integer(target, spec):
    service = HttpExecutionService(
        transport_factory=lambda _: httpx.MockTransport(
            lambda request: httpx.Response(200)
        )
    )

    with pytest.raises(InvalidQueryParametersError):
        await service.execute(
            target=target,
            spec=spec,
            method="GET",
            path="/users",
            query_params={"limit": True},
        )


@pytest.mark.anyio
async def test_rejects_different_server_hostname(target, spec):
    wrong_target = ValidatedTarget(
        url="https://other.example.com/v1",
        hostname="other.example.com",
        port=443,
        resolved_addresses=("93.184.216.34",),
    )

    service = HttpExecutionService()

    with pytest.raises(ServerTargetMismatchError):
        await service.execute(
            target=wrong_target,
            spec=spec,
            method="GET",
            path="/users",
            query_params={"limit": 10},
        )


@pytest.mark.anyio
async def test_rejects_different_server_port(target, spec):
    wrong_target = ValidatedTarget(
        url="https://api.example.com:8443/v1",
        hostname="api.example.com",
        port=8443,
        resolved_addresses=("93.184.216.34",),
    )

    service = HttpExecutionService()

    with pytest.raises(ServerTargetMismatchError):
        await service.execute(
            target=wrong_target,
            spec=spec,
            method="GET",
            path="/users",
            query_params={"limit": 10},
        )


@pytest.mark.anyio
async def test_rejects_different_server_base_path(target, spec):
    wrong_target = ValidatedTarget(
        url="https://api.example.com/v2",
        hostname="api.example.com",
        port=443,
        resolved_addresses=("93.184.216.34",),
    )

    service = HttpExecutionService()

    with pytest.raises(ServerTargetMismatchError):
        await service.execute(
            target=wrong_target,
            spec=spec,
            method="GET",
            path="/users",
            query_params={"limit": 10},
        )


@pytest.mark.anyio
async def test_rejects_spec_without_declared_servers(target, spec):
    spec_without_servers = spec.model_copy(
        update={"servers": [], "base_url": None}
    )

    service = HttpExecutionService()

    with pytest.raises(ServerTargetMismatchError):
        await service.execute(
            target=target,
            spec=spec_without_servers,
            method="GET",
            path="/users",
            query_params={"limit": 10},
        )