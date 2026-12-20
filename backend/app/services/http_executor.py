import logging
import re
import time
from dataclasses import dataclass
from typing import Callable, Mapping
from urllib.parse import unquote

import httpx

from app.schemas.openapi import ParsedOpenAPISpec
from app.security.pinned_transport import PinnedIPTransport
from app.security.target_validator import ValidatedTarget
from app.services.operation_validator import resolve_documented_operation

logger = logging.getLogger(__name__)

MAX_RESPONSE_BYTES = 1_048_576
DEFAULT_TIMEOUT_SECONDS = 5.0
MAX_PATH_DECODE_PASSES = 5

QueryParameters = Mapping[str, str | int | float | bool]


class HttpExecutionError(Exception):
    """Base exception for HTTP execution failures."""


class UnsupportedMethodError(HttpExecutionError):
    """Raised when an unsupported HTTP method is requested."""


class InvalidOperationPathError(HttpExecutionError):
    """Raised when an operation path is invalid or unsafe."""


class ServerTargetMismatchError(HttpExecutionError):
    """Raised when the validated target is not declared by the OpenAPI spec."""


class ResponseTooLargeError(HttpExecutionError):
    """Raised when a response exceeds the configured size limit."""


class HttpExecutionTimeoutError(HttpExecutionError):
    """Raised when an HTTP request exceeds its timeout."""


@dataclass(frozen=True)
class ExecutionResponse:
    method: str
    url: str
    status_code: int
    headers: dict[str, str]
    body: bytes
    response_time_ms: float


TransportFactory = Callable[
    [ValidatedTarget],
    httpx.AsyncBaseTransport,
]


def validate_target_matches_spec(
    target: ValidatedTarget,
    spec: ParsedOpenAPISpec,
) -> None:
    """Require the validated target to match a declared HTTPS server."""

    if not spec.servers:
        raise ServerTargetMismatchError(
            "The OpenAPI specification does not declare a server."
        )

    try:
        target_url = httpx.URL(target.url)
    except (TypeError, ValueError) as exc:
        raise ServerTargetMismatchError("The validated target URL is invalid.") from exc

    if (
        target_url.scheme != "https"
        or not target_url.host
        or target_url.username
        or target_url.password
        or target_url.query
        or target_url.fragment
        or target_url.host.lower().rstrip(".") != target.hostname.lower().rstrip(".")
        or (target_url.port or 443) != target.port
    ):
        raise ServerTargetMismatchError(
            "The target URL is inconsistent with its validated details."
        )

    target_path = target_url.path.rstrip("/") or "/"

    for server in spec.servers:
        try:
            server_url = httpx.URL(server.url)
        except (TypeError, ValueError):
            continue

        if (
            server_url.scheme != "https"
            or not server_url.host
            or server_url.username
            or server_url.password
            or server_url.query
            or server_url.fragment
            or "{" in server.url
            or "}" in server.url
        ):
            continue

        server_path = server_url.path.rstrip("/") or "/"

        if (
            server_url.host.lower().rstrip(".") == target.hostname.lower().rstrip(".")
            and (server_url.port or 443) == target.port
            and server_path == target_path
        ):
            return

    raise ServerTargetMismatchError(
        "The validated target does not match any declared OpenAPI server."
    )


def _validate_operation_path(path: str) -> None:
    """Reject malformed, encoded, or relative operation paths."""

    if not isinstance(path, str) or not path:
        raise InvalidOperationPathError("Operation path is required.")

    if not path.startswith("/") or path.startswith("//"):
        raise InvalidOperationPathError(
            "Operation path must start with exactly one slash."
        )

    if any(segment in {".", ".."} for segment in path.split("/")):
        raise InvalidOperationPathError("Relative path segments are not permitted.")

    if "\\" in path or "?" in path or "#" in path:
        raise InvalidOperationPathError(
            "Operation path contains unsupported characters."
        )

    if any(ord(character) < 32 or ord(character) == 127 for character in path):
        raise InvalidOperationPathError("Operation path contains control characters.")

    decoded_path = path

    for _ in range(MAX_PATH_DECODE_PASSES):
        try:
            next_path = unquote(decoded_path, errors="strict")
        except UnicodeDecodeError as exc:
            raise InvalidOperationPathError(
                "Operation path contains invalid URL encoding."
            ) from exc

        if next_path == decoded_path:
            break

        decoded_path = next_path

        if "\\" in decoded_path:
            raise InvalidOperationPathError("Encoded backslashes are not permitted.")

        if any(segment in {".", ".."} for segment in decoded_path.split("/")):
            raise InvalidOperationPathError("Relative path segments are not permitted.")

    else:
        if unquote(decoded_path) != decoded_path:
            raise InvalidOperationPathError(
                "Operation path contains excessive URL encoding."
            )

    if re.search(r"%(?![0-9a-fA-F]{2})", decoded_path):
        raise InvalidOperationPathError(
            "Operation path contains malformed URL encoding."
        )


def build_operation_url(
    target: ValidatedTarget,
    path: str,
) -> str:
    """Combine a validated API base URL with an operation path."""

    _validate_operation_path(path)

    url = f"{target.url.rstrip('/')}/{path.lstrip('/')}"
    parsed_url = httpx.URL(url)

    parsed_port = parsed_url.port or 443

    if (
        parsed_url.scheme != "https"
        or parsed_url.host.lower().rstrip(".") != target.hostname.lower().rstrip(".")
        or parsed_port != target.port
    ):
        raise InvalidOperationPathError(
            "Operation URL does not match the validated target."
        )

    return str(parsed_url)


class HttpExecutionService:
    """Execute documented GET and HEAD operations against a validated target."""

    def __init__(
        self,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        max_response_bytes: int = MAX_RESPONSE_BYTES,
        transport_factory: TransportFactory = PinnedIPTransport,
    ) -> None:
        if timeout_seconds <= 0:
            raise ValueError("Timeout must be greater than zero.")

        if max_response_bytes <= 0:
            raise ValueError("Response size limit must be greater than zero.")

        self.timeout_seconds = timeout_seconds
        self.max_response_bytes = max_response_bytes
        self.transport_factory = transport_factory

    async def execute(
        self,
        target: ValidatedTarget,
        spec: ParsedOpenAPISpec,
        method: str,
        path: str,
        query_params: QueryParameters | None = None,
    ) -> ExecutionResponse:
        """Execute only an operation documented in the parsed specification."""

        operation, validated_params = resolve_documented_operation(
            spec=spec,
            method=method,
            path=path,
            query_params=query_params,
        )

        validate_target_matches_spec(target, spec)

        return await self._execute(
            target=target,
            method=operation.method,
            path=operation.path,
            query_params=validated_params,
        )

    async def _execute(
        self,
        target: ValidatedTarget,
        method: str,
        path: str,
        query_params: QueryParameters | None = None,
    ) -> ExecutionResponse:
        """Perform the low-level HTTP request after operation validation."""

        normalized_method = method.upper()

        if normalized_method not in {"GET", "HEAD"}:
            raise UnsupportedMethodError("Only GET and HEAD requests are permitted.")

        url = build_operation_url(target, path)
        transport = self.transport_factory(target)
        timeout = httpx.Timeout(self.timeout_seconds)
        started_at = time.perf_counter()

        try:
            async with httpx.AsyncClient(
                transport=transport,
                timeout=timeout,
                follow_redirects=False,
                trust_env=False,
            ) as client:

                async with client.stream(
                    method=normalized_method,
                    url=url,
                    params=dict(query_params or {}),
                ) as response:

                    body = bytearray()

                    async for chunk in response.aiter_bytes():
                        if len(body) + len(chunk) > self.max_response_bytes:
                            raise ResponseTooLargeError(
                                f"Response exceeded the "
                                f"{self.max_response_bytes}-byte limit."
                            )

                        body.extend(chunk)

                    elapsed_ms = (time.perf_counter() - started_at) * 1000

                    return ExecutionResponse(
                        method=normalized_method,
                        url=str(response.url),
                        status_code=response.status_code,
                        headers=dict(response.headers),
                        body=bytes(body),
                        response_time_ms=round(elapsed_ms, 2),
                    )

        except httpx.TimeoutException as exc:
            raise HttpExecutionTimeoutError(
                "HTTP request exceeded the configured timeout."
            ) from exc

        except httpx.RequestError as exc:
            logger.exception(
                "HTTP request failed during API test execution."
            )
            raise HttpExecutionError(
                "The API request could not be completed."
            ) from exc
