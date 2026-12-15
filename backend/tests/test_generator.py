import pytest

from app.agents.generator import (
    GeneratorService,
    GeneratorValidationError,
    validate_generator_draft,
)
from app.schemas.agents import (
    GeneratorAssertion,
    GeneratorCaseDraft,
    GeneratorDraft,
    PlannerPlan,
    PlannerScenario,
)
from app.schemas.openapi import (
    OpenAPIOperation,
    OpenAPIResponse,
    ParsedOpenAPISpec,
)

from pydantic import ValidationError


def make_spec():
    return ParsedOpenAPISpec(
        title="Demo API",
        version="1.0.0",
        openapi_version="3.0.3",
        servers=[],
        operations=[
            OpenAPIOperation(
                path="/users",
                method="GET",
                responses=[
                    OpenAPIResponse(
                        status_code="200",
                        description="Successful response",
                        content_schemas={
                            "application/json": {
                                "type": "object",
                                "properties": {
                                    "id": {"type": "integer"},
                                    "name": {"type": "string"},
                                    "role": {
                                        "type": "string",
                                        "enum": ["admin", "user"],
                                    },
                                },
                                "required": ["id", "name"],
                            }
                        },
                    )
                ],
            )
        ],
    )


def make_plan():
    return PlannerPlan(
        api_name="Demo API",
        api_version="1.0.0",
        scenarios=[
            PlannerScenario(
                operation_path="/users",
                method="GET",
                scenario_type="happy_path",
                description="Retrieve users successfully.",
                rationale="Verify the documented users endpoint.",
                query_parameters={},
                expected_status_code=200,
                priority=1,
            )
        ],
    )


def make_draft(assertions=None):
    return GeneratorDraft(
        test_cases=[
            GeneratorCaseDraft(
                endpoint="/users",
                method="GET",
                scenario_type="happy_path",
                description="Retrieve users and validate the response.",
                category="HAPPY_PATH",
                query_parameters={},
                expected_status_code=200,
                assertions=assertions or [],
            )
        ]
    )


def test_generator_validates_a_documented_test_case():
    result = validate_generator_draft(
        make_draft(),
        make_plan(),
        make_spec(),
    )

    assert result.api_name == "Demo API"
    assert len(result.test_cases) == 1
    assert result.test_cases[0].endpoint == "/users"
    assert result.test_cases[0].method == "GET"
    assert result.test_cases[0].expected_status == 200
    assert result.test_cases[0].category == "HAPPY_PATH"


def test_required_property_exists_assertion_is_valid():
    assertion = GeneratorAssertion(
        json_path="$.id",
        assertion_type="exists",
    )

    result = validate_generator_draft(
        make_draft([assertion]),
        make_plan(),
        make_spec(),
    )

    assert len(result.test_cases[0].assertions) == 1


def test_documented_property_type_assertion_is_valid():
    assertion = GeneratorAssertion(
        json_path="$.id",
        assertion_type="type",
        expected_type="integer",
    )

    result = validate_generator_draft(
        make_draft([assertion]),
        make_plan(),
        make_spec(),
    )

    assert result.test_cases[0].assertions[0].expected_type == "integer"


def test_documented_enum_assertion_is_valid():
    assertion = GeneratorAssertion(
        json_path="$.role",
        assertion_type="equals",
        expected_value="admin",
    )

    result = validate_generator_draft(
        make_draft([assertion]),
        make_plan(),
        make_spec(),
    )

    assert result.test_cases[0].assertions[0].expected_value == "admin"


def test_undocumented_response_property_is_rejected():
    assertion = GeneratorAssertion(
        json_path="$.password",
        assertion_type="exists",
    )

    with pytest.raises(
        GeneratorValidationError,
        match="not documented",
    ):
        validate_generator_draft(
            make_draft([assertion]),
            make_plan(),
            make_spec(),
        )


def test_non_required_property_exists_assertion_is_rejected():
    assertion = GeneratorAssertion(
        json_path="$.role",
        assertion_type="exists",
    )

    with pytest.raises(
        GeneratorValidationError,
        match="not documented as a required property",
    ):
        validate_generator_draft(
            make_draft([assertion]),
            make_plan(),
            make_spec(),
        )


def test_incorrect_documented_property_type_is_rejected():
    assertion = GeneratorAssertion(
        json_path="$.id",
        assertion_type="type",
        expected_type="string",
    )

    with pytest.raises(
        GeneratorValidationError,
        match="does not match",
    ):
        validate_generator_draft(
            make_draft([assertion]),
            make_plan(),
            make_spec(),
        )


def test_value_outside_documented_enum_is_rejected():
    assertion = GeneratorAssertion(
        json_path="$.role",
        assertion_type="equals",
        expected_value="superuser",
    )

    with pytest.raises(
        GeneratorValidationError,
        match="not in its documented enum",
    ):
        validate_generator_draft(
            make_draft([assertion]),
            make_plan(),
            make_spec(),
        )


def test_undocumented_expected_status_is_rejected():
    draft = make_draft()
    draft.test_cases[0].expected_status_code = 201

    with pytest.raises(
        GeneratorValidationError,
        match="not documented",
    ):
        validate_generator_draft(
            draft,
            make_plan(),
            make_spec(),
        )


def test_generator_cannot_change_planner_expected_status():
    draft = make_draft()
    draft.test_cases[0].expected_status_code = 200

    plan = make_plan()
    plan.scenarios[0].expected_status_code = 404

    with pytest.raises(
        GeneratorValidationError,
        match="differs from the Planner",
    ):
        validate_generator_draft(
            draft,
            plan,
            make_spec(),
        )


def test_generator_cannot_add_an_unapproved_endpoint():
    draft = make_draft()
    draft.test_cases[0].endpoint = "/admin"

    with pytest.raises(
        GeneratorValidationError,
        match="not approved by the Planner",
    ):
        validate_generator_draft(
            draft,
            make_plan(),
            make_spec(),
        )


def test_generator_must_return_exactly_one_case_per_scenario():
    with pytest.raises(ValidationError, match="at least 1"):
        GeneratorDraft(test_cases=[])


def test_head_operation_cannot_have_body_assertions():
    plan = make_plan()
    plan.scenarios[0].method = "HEAD"

    spec = make_spec()
    spec.operations[0].method = "HEAD"

    draft = make_draft([
        GeneratorAssertion(
            json_path="$.id",
            assertion_type="exists",
        )
    ])
    draft.test_cases[0].method = "HEAD"

    with pytest.raises(
        GeneratorValidationError,
        match="HEAD test cases",
    ):
        validate_generator_draft(draft, plan, spec)


class FakeStructuredModel:
    def __init__(self, response):
        self.response = response

    def invoke(self, messages):
        return self.response


def test_generator_service_uses_injected_model():
    fake_model = FakeStructuredModel(make_draft())

    service = GeneratorService(model=fake_model)

    result = service.generate_test_cases(
        make_plan(),
        make_spec(),
    )

    assert len(result.test_cases) == 1
    assert result.test_cases[0].endpoint == "/users"
