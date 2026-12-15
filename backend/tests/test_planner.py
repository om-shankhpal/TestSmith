import pytest

from app.agents.planner import (
    PlannerService,
    PlannerValidationError,
    validate_planner_draft,
)
from app.schemas.agents import PlannerDraft, PlannerScenario
from app.services.openapi_parser import parse_openapi_document


SAMPLE_SPEC = {
    "openapi": "3.0.3",
    "info": {
        "title": "Planner Test API",
        "version": "1.0.0",
    },
    "servers": [
        {"url": "https://api.example.com"}
    ],
    "paths": {
        "/users": {
            "get": {
                "summary": "Get users",
                "parameters": [
                    {
                        "name": "limit",
                        "in": "query",
                        "required": True,
                        "schema": {
                            "type": "integer",
                            "enum": [10, 20, 50],
                        },
                    }
                ],
                "responses": {
                    "200": {"description": "Successful response"},
                    "400": {"description": "Invalid request"},
                },
            }
        }
    },
}


@pytest.fixture
def parsed_spec():
    return parse_openapi_document(SAMPLE_SPEC)


def make_scenario(**overrides):
    data = {
        "operation_path": "/users",
        "method": "GET",
        "scenario_type": "happy_path",
        "description": "Retrieve users with a documented page size.",
        "rationale": "Verifies the documented successful retrieval behavior.",
        "query_parameters": {"limit": 10},
        "expected_status_code": 200,
        "priority": 1,
    }
    data.update(overrides)
    return PlannerScenario.model_validate(data)


class FakeStructuredModel:
    def __init__(self, response):
        self.response = response
        self.last_prompt = None

    def invoke(self, prompt):
        self.last_prompt = prompt
        return self.response


def test_valid_plan_is_accepted(parsed_spec):
    draft = PlannerDraft(
        scenarios=[make_scenario()]
    )

    plan = validate_planner_draft(draft, parsed_spec)

    assert plan.api_name == "Planner Test API"
    assert plan.api_version == "1.0.0"
    assert len(plan.scenarios) == 1
    assert plan.scenarios[0].query_parameters == {"limit": 10}


def test_planner_service_uses_injected_model(parsed_spec):
    fake_model = FakeStructuredModel(
        PlannerDraft(scenarios=[make_scenario()])
    )
    planner = PlannerService(model=fake_model)

    plan = planner.generate_plan(parsed_spec)

    assert len(plan.scenarios) == 1
    assert "Planner Test API" in fake_model.last_prompt
    assert "/users" in fake_model.last_prompt


def test_undocumented_operation_is_rejected(parsed_spec):
    draft = PlannerDraft(
        scenarios=[
            make_scenario(operation_path="/admin")
        ]
    )

    with pytest.raises(PlannerValidationError, match="Undocumented operation"):
        validate_planner_draft(draft, parsed_spec)


def test_undocumented_method_is_rejected(parsed_spec):
    draft = PlannerDraft(
        scenarios=[
            make_scenario(method="HEAD")
        ]
    )

    with pytest.raises(PlannerValidationError, match="Undocumented operation"):
        validate_planner_draft(draft, parsed_spec)


def test_undocumented_query_parameter_is_rejected(parsed_spec):
    draft = PlannerDraft(
        scenarios=[
            make_scenario(
                query_parameters={
                    "limit": 10,
                    "admin": True,
                }
            )
        ]
    )

    with pytest.raises(
        PlannerValidationError,
        match="Undocumented query parameter",
    ):
        validate_planner_draft(draft, parsed_spec)


def test_missing_required_parameter_is_rejected(parsed_spec):
    draft = PlannerDraft(
        scenarios=[
            make_scenario(query_parameters={})
        ]
    )

    with pytest.raises(
        PlannerValidationError,
        match="Required query parameter is missing",
    ):
        validate_planner_draft(draft, parsed_spec)


def test_wrong_parameter_type_is_rejected(parsed_spec):
    draft = PlannerDraft(
        scenarios=[
            make_scenario(
                query_parameters={"limit": "ten"}
            )
        ]
    )

    with pytest.raises(
        PlannerValidationError,
        match="Invalid value for query parameter",
    ):
        validate_planner_draft(draft, parsed_spec)


def test_value_outside_documented_enum_is_rejected(parsed_spec):
    draft = PlannerDraft(
        scenarios=[
            make_scenario(
                query_parameters={"limit": 999}
            )
        ]
    )

    with pytest.raises(
        PlannerValidationError,
        match="Invalid value for query parameter",
    ):
        validate_planner_draft(draft, parsed_spec)


def test_boolean_is_not_accepted_as_integer(parsed_spec):
    draft = PlannerDraft(
        scenarios=[
            make_scenario(
                query_parameters={"limit": True}
            )
        ]
    )

    with pytest.raises(
        PlannerValidationError,
        match="Invalid value for query parameter",
    ):
        validate_planner_draft(draft, parsed_spec)


def test_undocumented_expected_status_is_rejected(parsed_spec):
    draft = PlannerDraft(
        scenarios=[
            make_scenario(expected_status_code=500)
        ]
    )

    with pytest.raises(
        PlannerValidationError,
        match="Expected status code is not documented",
    ):
        validate_planner_draft(draft, parsed_spec)


def test_boundary_scenario_requires_documented_enum(parsed_spec):
    draft = PlannerDraft(
        scenarios=[
            make_scenario(
                scenario_type="boundary_value",
                query_parameters={"limit": 50},
            )
        ]
    )

    plan = validate_planner_draft(draft, parsed_spec)

    assert plan.scenarios[0].scenario_type == "boundary_value"


def test_duplicate_scenarios_are_removed(parsed_spec):
    draft = PlannerDraft(
        scenarios=[
            make_scenario(),
            make_scenario(),
        ]
    )

    plan = validate_planner_draft(draft, parsed_spec)

    assert len(plan.scenarios) == 1


def test_empty_specification_is_rejected():
    spec = parse_openapi_document(
        {
            "openapi": "3.0.3",
            "info": {"title": "Empty API", "version": "1.0.0"},
            "paths": {},
        }
    )

    draft = PlannerDraft(
        scenarios=[make_scenario()]
    )

    with pytest.raises(
        PlannerValidationError,
        match="no supported operations",
    ):
        validate_planner_draft(draft, spec)
