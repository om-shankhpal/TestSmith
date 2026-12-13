
import math
from typing import Mapping

from app.schemas.openapi import OpenAPIOperation, ParsedOpenAPISpec


class UndocumentedOperationError(ValueError):
    """Raised when a requested operation is absent from the parsed specification."""


class InvalidQueryParametersError(ValueError):
    """Raised when query parameters do not match the documented operation."""


def _matches_type(value: object, schema_type: str) -> bool:
    if schema_type == "string":
        return isinstance(value, str)

    if schema_type == "integer":
        return isinstance(value, int) and not isinstance(value, bool)

    if schema_type == "number":
        return (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value)
        )

    if schema_type == "boolean":
        return isinstance(value, bool)

    return False


def resolve_documented_operation(
    spec: ParsedOpenAPISpec,
    method: str,
    path: str,
    query_params: Mapping[str, str | int | float | bool] | None = None,
) -> tuple[OpenAPIOperation, dict[str, str | int | float | bool]]:
    """Find an exact documented operation and validate its query parameters."""

    if not isinstance(method, str) or not isinstance(path, str):
        raise UndocumentedOperationError(
            "A valid HTTP method and operation path are required."
        )

    normalized_method = method.upper()

    operation = next(
        (
            item
            for item in spec.operations
            if item.method == normalized_method and item.path == path
        ),
        None,
    )

    if operation is None:
        raise UndocumentedOperationError(
            f"{normalized_method} {path} is not documented in the OpenAPI specification."
        )

    if query_params is None:
        supplied_params = {}
    elif isinstance(query_params, Mapping):
        supplied_params = dict(query_params)
    else:
        raise InvalidQueryParametersError(
            "Query parameters must be supplied as a mapping."
        )

    documented = {parameter.name: parameter for parameter in operation.parameters}

    unknown_names = set(supplied_params) - set(documented)

    if unknown_names:
        raise InvalidQueryParametersError(
            "Undocumented query parameters: "
            + ", ".join(sorted(str(name) for name in unknown_names))
        )

    validated: dict[str, str | int | float | bool] = {}

    for name, parameter in documented.items():
        if name not in supplied_params:
            if parameter.required:
                raise InvalidQueryParametersError(
                    f"Required query parameter '{name}' is missing."
                )
            continue

        value = supplied_params[name]

        if not isinstance(name, str) or not name:
            raise InvalidQueryParametersError(
                "Query parameter names must be non-empty strings."
            )

        if not _matches_type(value, parameter.schema_type):
            raise InvalidQueryParametersError(
                f"Query parameter '{name}' must have type "
                f"'{parameter.schema_type}'."
            )

        if parameter.enum and not any(
            type(value) is type(allowed) and value == allowed
            for allowed in parameter.enum
        ):
            raise InvalidQueryParametersError(
                f"Query parameter '{name}' must be one of its documented enum values."
            )

        validated[name] = value

    return operation, validated
