import re
import json
from json import JSONDecodeError
from typing import Any

from app.schemas.openapi import (
    OpenAPIParameter,
    OpenAPIOperation,
    OpenAPIResponse,
    OpenAPIServer,
    ParsedOpenAPISpec,
)

HTTP_METHODS = {
    "get",
    "put",
    "post",
    "delete",
    "options",
    "head",
    "patch",
    "trace",
}

SUPPORTED_METHODS = {"get", "head"}


def parse_openapi_json(raw_json: str) -> ParsedOpenAPISpec:
    """Load and parse an OpenAPI document from JSON text."""

    if not isinstance(raw_json, str) or not raw_json.strip():
        raise ValueError("The uploaded JSON document is empty.")

    try:
        document = json.loads(raw_json)
    except JSONDecodeError as exc:
        raise ValueError(
            f"Invalid JSON document: {exc.msg} at line {exc.lineno}, "
            f"column {exc.colno}."
        ) from exc

    return parse_openapi_document(document)


def parse_openapi_document(document: dict[str, Any]) -> ParsedOpenAPISpec:
    """
    Validate and normalize an OpenAPI 3.x JSON document.

    Only GET and HEAD operations without path parameters are extracted.
    Unsupported operations are recorded as warnings.
    """

    if not isinstance(document, dict):
        raise ValueError("The OpenAPI document must be a JSON object.")

    openapi_version = document.get("openapi")

    if not isinstance(openapi_version, str) or not re.fullmatch(
        r"3\.\d+\.\d+", openapi_version
    ):
        raise ValueError("Only valid OpenAPI 3.x version strings are supported.")

    info = document.get("info")

    if not isinstance(info, dict):
        raise ValueError("The OpenAPI document must contain an info object.")

    title = info.get("title")
    version = info.get("version")

    if not isinstance(title, str) or not title.strip():
        raise ValueError("The OpenAPI info.title field is required.")

    if not isinstance(version, str) or not version.strip():
        raise ValueError("The OpenAPI info.version field is required.")

    paths = document.get("paths")

    if not isinstance(paths, dict):
        raise ValueError("The OpenAPI document must contain a paths object.")

    warnings: list[str] = []
    servers: list[OpenAPIServer] = []
    operations: list[OpenAPIOperation] = []

    raw_servers = document.get("servers", [])

    if not isinstance(raw_servers, list):
        raise ValueError("The OpenAPI servers field must be an array.")

    for server in raw_servers:
        if not isinstance(server, dict):
            warnings.append("Ignored an invalid server definition.")
            continue

        url = server.get("url")

        if isinstance(url, str) and url.strip():
            servers.append(OpenAPIServer(url=url.strip()))
        else:
            warnings.append("Ignored a server without a valid URL.")

    for path, path_item in paths.items():
        if not isinstance(path, str) or not path.startswith("/"):
            warnings.append(f"Ignored invalid API path: {path}")
            continue

        if not isinstance(path_item, dict):
            warnings.append(f"Ignored invalid path definition: {path}")
            continue

        if "{" in path or "}" in path:
            warnings.append(f"Skipped {path}: parameterized paths are not supported.")
            continue

        path_parameters = path_item.get("parameters", [])

        if not isinstance(path_parameters, list):
            warnings.append(f"Ignored {path}: path-level parameters must be an array.")
            path_parameters = []

        for method, operation_data in path_item.items():
            method_lower = method.lower()

            if method_lower not in HTTP_METHODS:
                continue

            if method_lower not in SUPPORTED_METHODS:
                warnings.append(
                    f"Skipped {method.upper()} {path}: "
                    "only GET and HEAD are supported."
                )
                continue

            if not isinstance(operation_data, dict):
                warnings.append(f"Skipped {method.upper()} {path}: invalid operation.")
                continue

            operation_parameters = operation_data.get("parameters", [])

            if not isinstance(operation_parameters, list):
                warnings.append(
                    f"Skipped {method.upper()} {path}: "
                    "operation parameters must be an array."
                )
                continue

            combined_parameters = {
                (item.get("name"), item.get("in")): item
                for item in path_parameters + operation_parameters
                if isinstance(item, dict)
                and isinstance(item.get("name"), str)
                and isinstance(item.get("in"), str)
            }

            parsed_parameters: list[OpenAPIParameter] = []

            for parameter in combined_parameters.values():
                if "$ref" in parameter:
                    warnings.append(
                        f"Ignored referenced parameter in " f"{method.upper()} {path}."
                    )
                    continue

                if parameter.get("in") != "query":
                    warnings.append(
                        f"Ignored non-query parameter "
                        f"'{parameter.get('name')}' in "
                        f"{method.upper()} {path}."
                    )
                    continue

                schema = parameter.get("schema", {})

                if not isinstance(schema, dict):
                    warnings.append(
                        f"Ignored invalid schema for query parameter "
                        f"'{parameter['name']}' in {path}."
                    )
                    continue

                parameter_data = {
                    "name": parameter["name"],
                    "location": "query",
                    "required": parameter.get("required", False),
                    "schema_type": schema.get("type", "string"),
                    "description": parameter.get("description"),
                    "default": schema.get("default"),
                    "example": parameter.get(
                        "example",
                        schema.get("example"),
                    ),
                    "enum": schema.get("enum", []),
                }

                parsed_parameters.append(OpenAPIParameter(**parameter_data))

            raw_responses = operation_data.get("responses", {})

            if not isinstance(raw_responses, dict):
                warnings.append(
                    f"Skipped {method.upper()} {path}: " "responses must be an object."
                )
                continue

            parsed_responses: list[OpenAPIResponse] = []

            for status_code, response_data in raw_responses.items():
                if not isinstance(response_data, dict):
                    warnings.append(
                        f"Ignored invalid response {status_code} "
                        f"for {method.upper()} {path}."
                    )
                    continue

                if "$ref" in response_data:
                    warnings.append(
                        f"Ignored referenced response {status_code} "
                        f"for {method.upper()} {path}."
                    )
                    continue

                raw_content = response_data.get("content", {})
                content_schemas: dict[str, Any] = {}

                if not isinstance(raw_content, dict):
                    warnings.append(
                        f"Ignored invalid content definition for response "
                        f"{status_code} in {method.upper()} {path}."
                    )
                else:
                    for media_type, media_data in raw_content.items():
                        if not isinstance(media_data, dict):
                            warnings.append(
                                f"Ignored invalid media type definition "
                                f"'{media_type}' in response {status_code}."
                            )
                            continue

                        schema = media_data.get("schema")

                        if schema is None:
                            continue

                        if not isinstance(schema, dict):
                            warnings.append(
                                f"Ignored invalid response schema for "
                                f"'{media_type}' in response {status_code}."
                            )
                            continue

                        content_schemas[media_type] = schema

                parsed_responses.append(
                    OpenAPIResponse(
                        status_code=str(status_code),
                        description=response_data.get("description", ""),
                        content_schemas=content_schemas,
                    )
                )

            operations.append(
                OpenAPIOperation(
                    path=path,
                    method=method_lower.upper(),
                    operation_id=operation_data.get("operationId"),
                    summary=operation_data.get("summary"),
                    description=operation_data.get("description"),
                    parameters=parsed_parameters,
                    responses=parsed_responses,
                )
            )

    if not operations:
        warnings.append("No supported GET or HEAD operations were found.")

    return ParsedOpenAPISpec(
        title=title.strip(),
        version=version.strip(),
        description=info.get("description"),
        openapi_version=openapi_version,
        base_url=servers[0].url if servers else None,
        servers=servers,
        operations=operations,
        warnings=warnings,
    )
