from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


ScenarioType = Literal[
    "happy_path",
    "boundary_value",
    "response_validation",
]


class PlannerScenario(BaseModel):
    """A proposed, specification-grounded API test scenario."""

    model_config = ConfigDict(extra="forbid")

    operation_path: str
    method: Literal["GET", "HEAD"]
    scenario_type: ScenarioType
    description: str = Field(min_length=5, max_length=500)
    rationale: str = Field(min_length=5, max_length=500)
    query_parameters: dict[str, Any] = Field(default_factory=dict)
    expected_status_code: int | None = None
    priority: int = Field(ge=1, le=5)


class PlannerDraft(BaseModel):
    """Raw structured output expected from the Planner model."""

    model_config = ConfigDict(extra="forbid")

    scenarios: list[PlannerScenario] = Field(min_length=1, max_length=10)


class PlannerPlan(BaseModel):
    """A validated plan ready for the next workflow stage."""

    api_name: str
    api_version: str
    scenarios: list[PlannerScenario]
