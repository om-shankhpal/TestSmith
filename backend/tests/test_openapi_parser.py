
import copy
import json

import pytest

from app.services.openapi_parser import (
    parse_openapi_document,
    parse_openapi_json,
)


SAMPLE_OPENAPI = {
    "openapi": "3.0.3",
    "info": {
        "title": "Demo API",
        "version": "1.0.0",
        "description": "A sample API for parser testing.",
    },
    "servers": [
        {"url": "https://api.example.com"}
    ],
    "paths": {
        "/users": {
            "get": {
                "operationId": "getUsers",
                "summary": "Get users",
                "parameters": [
                    {
                        "name": "limit",
                        "in": "query",
                        "required": False,
                        "schema": {
                            "type": "integer",
                            "default": 10,
                        },
                    }
                ],
                "responses": {
                    "200": {"description": "Successful response"},
                    "404": {"description": "Not found"},
                },
            },
            "post": {
                "summary": "Create user",
                "responses": {
                    "201": {"description": "Created"}
                },
            },
        },
        "/users/{user_id}": {
            "get": {
                "summary": "Get one user",
                "responses": {
                    "200": {"description": "Successful response"}
                },
            }
        },
        "/health": {
            "head": {
                "summary": "Health check",
                "responses": {
                    "200": {"description": "Healthy"}
                },
            }
        },
    },
}


def test_parse_valid_openapi_document():
    result = parse_openapi_document(SAMPLE_OPENAPI)

    assert result.title == "Demo API"
    assert result.version == "1.0.0"
    assert result.openapi_version == "3.0.3"

    assert len(result.servers) == 1
    assert result.servers[0].url == "https://api.example.com"

    assert len(result.operations) == 2


def test_only_get_and_head_are_extracted():
    result = parse_openapi_document(SAMPLE_OPENAPI)

    methods = [operation.method for operation in result.operations]

    assert methods == ["GET", "HEAD"]


def test_query_parameters_are_extracted():
    result = parse_openapi_document(SAMPLE_OPENAPI)

    get_operation = result.operations[0]

    assert len(get_operation.parameters) == 1
    assert get_operation.parameters[0].name == "limit"
    assert get_operation.parameters[0].location == "query"
    assert get_operation.parameters[0].schema_type == "integer"
    assert get_operation.parameters[0].default == 10


def test_responses_are_extracted():
    result = parse_openapi_document(SAMPLE_OPENAPI)

    get_operation = result.operations[0]

    status_codes = [
        response.status_code
        for response in get_operation.responses
    ]

    assert status_codes == ["200", "404"]


def test_response_json_schema_is_extracted():
    document = copy.deepcopy(SAMPLE_OPENAPI)

    expected_schema = {
        "type": "object",
        "properties": {
            "id": {"type": "integer"},
            "name": {"type": "string"},
        },
        "required": ["id", "name"],
    }

    document["paths"]["/users"]["get"]["responses"]["200"]["content"] = {
        "application/json": {
            "schema": expected_schema
        }
    }

    result = parse_openapi_document(document)

    response = result.operations[0].responses[0]

    assert response.status_code == "200"
    assert response.content_schemas["application/json"] == expected_schema


def test_response_schema_reference_is_preserved():
    document = copy.deepcopy(SAMPLE_OPENAPI)

    expected_schema = {
        "$ref": "#/components/schemas/User"
    }

    document["paths"]["/users"]["get"]["responses"]["200"]["content"] = {
        "application/json": {
            "schema": expected_schema
        }
    }

    result = parse_openapi_document(document)

    response = result.operations[0].responses[0]

    assert response.content_schemas["application/json"] == expected_schema
    assert (
        response.content_schemas["application/json"]["$ref"]
        == "#/components/schemas/User"
    )


def test_response_without_body_has_empty_content_schemas():
    result = parse_openapi_document(SAMPLE_OPENAPI)

    get_operation = result.operations[0]

    not_found_response = get_operation.responses[1]

    assert not_found_response.status_code == "404"
    assert not_found_response.content_schemas == {}


def test_unsupported_operations_generate_warnings():
    result = parse_openapi_document(SAMPLE_OPENAPI)

    assert any(
        "only GET and HEAD are supported" in warning
        for warning in result.warnings
    )


def test_parameterized_paths_are_skipped():
    result = parse_openapi_document(SAMPLE_OPENAPI)

    paths = [operation.path for operation in result.operations]

    assert "/users/{user_id}" not in paths

    assert any(
        "parameterized paths are not supported" in warning
        for warning in result.warnings
    )


def test_invalid_openapi_version_is_rejected():
    document = {
        **SAMPLE_OPENAPI,
        "openapi": "2.0",
    }

    with pytest.raises(ValueError, match="valid OpenAPI 3.x"):
        parse_openapi_document(document)


def test_missing_info_is_rejected():
    document = {
        "openapi": "3.0.3",
        "paths": {},
    }

    with pytest.raises(ValueError, match="info object"):
        parse_openapi_document(document)


def test_parse_openapi_json_text():
    raw_json = json.dumps(SAMPLE_OPENAPI)

    result = parse_openapi_json(raw_json)

    assert result.title == "Demo API"
    assert len(result.operations) == 2


def test_invalid_json_is_rejected():
    raw_json = '{"openapi": "3.0.3", invalid}'

    with pytest.raises(ValueError, match="Invalid JSON document"):
        parse_openapi_json(raw_json)


def test_json_array_is_rejected():
    raw_json = json.dumps(["not", "an", "OpenAPI", "object"])

    with pytest.raises(ValueError, match="JSON object"):
        parse_openapi_json(raw_json)


@pytest.mark.parametrize(
    "invalid_version",
    ["3.invalid", "3.hello", "3.0", "3"],
)
def test_malformed_openapi_version_is_rejected(invalid_version):
    document = copy.deepcopy(SAMPLE_OPENAPI)
    document["openapi"] = invalid_version

    with pytest.raises(
        ValueError,
        match="valid OpenAPI 3.x version strings",
    ):
        parse_openapi_document(document)


@pytest.mark.parametrize(
    "valid_version",
    ["3.0.0", "3.0.3", "3.1.0", "3.1.1"],
)
def test_valid_openapi_3_versions_are_accepted(valid_version):
    document = copy.deepcopy(SAMPLE_OPENAPI)
    document["openapi"] = valid_version

    result = parse_openapi_document(document)

    assert result.openapi_version == valid_version



def test_operation_parameters_override_path_parameters():
    document = copy.deepcopy(SAMPLE_OPENAPI)

    document["paths"]["/users"]["parameters"] = [
        {
            "name": "limit",
            "in": "query",
            "schema": {"type": "integer", "default": 5},
        },
        {
            "name": "page",
            "in": "query",
            "schema": {"type": "integer", "default": 1},
        },
    ]

    document["paths"]["/users"]["get"]["parameters"] = [
        {
            "name": "limit",
            "in": "query",
            "schema": {"type": "integer", "default": 20},
        }
    ]

    result = parse_openapi_document(document)
    parameters = result.operations[0].parameters

    assert len(parameters) == 2

    limit = next(p for p in parameters if p.name == "limit")
    page = next(p for p in parameters if p.name == "page")

    assert limit.default == 20
    assert page.default == 1


def test_invalid_operation_parameters_skip_operation():
    document = copy.deepcopy(SAMPLE_OPENAPI)

    document["paths"]["/users"]["get"]["parameters"] = "invalid"

    result = parse_openapi_document(document)

    assert not any(
        operation.path == "/users" and operation.method == "GET"
        for operation in result.operations
    )

    assert any(
        "operation parameters must be an array" in warning
        for warning in result.warnings
    )


def test_invalid_response_media_definition_generates_warning():
    document = copy.deepcopy(SAMPLE_OPENAPI)

    document["paths"]["/users"]["get"]["responses"]["200"]["content"] = {
        "application/json": "invalid"
    }

    result = parse_openapi_document(document)
    response = result.operations[0].responses[0]

    assert response.status_code == "200"
    assert response.content_schemas == {}

    assert any(
        "Ignored invalid media type definition" in warning
        for warning in result.warnings
    )


def test_invalid_response_schema_generates_warning():
    document = copy.deepcopy(SAMPLE_OPENAPI)

    document["paths"]["/users"]["get"]["responses"]["200"]["content"] = {
        "application/json": {
            "schema": "invalid"
        }
    }

    result = parse_openapi_document(document)
    response = result.operations[0].responses[0]

    assert response.content_schemas == {}

    assert any(
        "Ignored invalid response schema" in warning
        for warning in result.warnings
    )


def test_base_url_is_extracted():
    result = parse_openapi_document(SAMPLE_OPENAPI)

    assert result.base_url == "https://api.example.com"


def test_base_url_is_none_when_no_servers_are_declared():
    document = copy.deepcopy(SAMPLE_OPENAPI)
    document.pop("servers")

    result = parse_openapi_document(document)

    assert result.base_url is None