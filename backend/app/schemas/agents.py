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


TestCaseCategory = Literal[
    "HAPPY_PATH",
    "BOUNDARY_VALUE",
    "RESPONSE_VALIDATION",
]


class GeneratorAssertion(BaseModel):
    """A deterministic assertion against a documented response property."""

    model_config = ConfigDict(extra="forbid")

    json_path: str = Field(min_length=3, max_length=500)
    assertion_type: Literal["exists", "type", "equals"]
    expected_type: Literal[
        "object", "array", "string", "integer", "number", "boolean", "null"
    ] | None = None
    expected_value: Any | None = None


class GeneratorCaseDraft(BaseModel):
    """One AI-proposed test case before deterministic validation."""

    model_config = ConfigDict(extra="forbid")

    endpoint: str
    method: Literal["GET", "HEAD"]
    scenario_type: ScenarioType
    description: str = Field(min_length=5, max_length=1000)
    category: TestCaseCategory
    query_parameters: dict[str, Any] = Field(default_factory=dict)
    expected_status_code: int
    assertions: list[GeneratorAssertion] = Field(default_factory=list, max_length=20)


class GeneratorDraft(BaseModel):
    """Structured response returned by the Generator model."""

    model_config = ConfigDict(extra="forbid")

    test_cases: list[GeneratorCaseDraft] = Field(min_length=1, max_length=10)


class GeneratedTestCase(BaseModel):
    """A validated test case ready for the execution workflow."""

    endpoint: str
    method: Literal["GET", "HEAD"]
    scenario: str
    category: TestCaseCategory
    query_parameters: dict[str, Any] = Field(default_factory=dict)
    expected_status: int
    assertions: list[GeneratorAssertion] = Field(default_factory=list)


class GeneratedTestSuite(BaseModel):
    """Validated Generator output for one API plan."""

    api_name: str
    api_version: str
    test_cases: list[GeneratedTestCase] = Field(min_length=1, max_length=10)

class AssertionExecutionResult(BaseModel):
    """Outcome of one deterministic response assertion."""

    json_path: str
    assertion_type: Literal["exists", "type", "equals"]
    passed: bool
    expected: Any | None = None
    actual: Any | None = None
    message: str


class ExecutedTestCaseResult(BaseModel):
    """Actual execution evidence for one generated test case."""

    endpoint: str
    method: Literal["GET", "HEAD"]
    scenario: str
    category: TestCaseCategory
    status: Literal["PASSED", "FAILED", "ERROR"]
    expected_status: int
    actual_status_code: int | None = None
    response_time_ms: float | None = None
    response_body: str | None = None
    response_json: dict | list | None = None
    response_headers: dict[str, str] | None = None
    assertion_results: list[AssertionExecutionResult] = Field(default_factory=list)
    error_message: str | None = None


class ExecutedTestSuite(BaseModel):
    """Aggregated results returned by the Executor Agent."""

    api_name: str
    api_version: str
    total_tests: int
    passed_tests: int
    failed_tests: int
    error_tests: int
    results: list[ExecutedTestCaseResult]

class AnalyzerFindingDraft(BaseModel):
    """AI-proposed interpretation of one failed test."""

    model_config = ConfigDict(extra="forbid")

    test_index: int = Field(ge=0, le=9)
    possible_explanation: str = Field(min_length=5, max_length=800)
    recommendation: str = Field(min_length=5, max_length=500)


class AnalyzerDraft(BaseModel):
    """Structured response expected from the Analyzer model."""

    model_config = ConfigDict(extra="forbid")

    summary: str = Field(min_length=5, max_length=1000)
    findings: list[AnalyzerFindingDraft] = Field(min_length=1, max_length=10)
    additional_scenarios: list[PlannerScenario] = Field(
        default_factory=list,
        max_length=10,
    )
    request_additional_testing: bool = False


class FailureFinding(BaseModel):
    """Failure analysis combining deterministic evidence and AI interpretation."""

    test_index: int
    endpoint: str
    method: Literal["GET", "HEAD"]
    status: Literal["FAILED", "ERROR"]
    observed_evidence: list[str]
    possible_explanation: str
    recommendation: str


class AnalysisReport(BaseModel):
    """Validated output of the Analyzer Agent."""

    api_name: str
    api_version: str
    analysis_round: int
    total_analyzed: int
    summary: str
    findings: list[FailureFinding] = Field(default_factory=list)
    additional_scenarios: list[PlannerScenario] = Field(default_factory=list)
    request_additional_testing: bool = False

class ReporterDraft(BaseModel):
    """AI-generated narrative content for the final QA report."""
    model_config = ConfigDict(extra="forbid")

    executive_summary: str = Field(min_length=10, max_length=2000)
    important_observations: list[str] = Field(default_factory=list, max_length=10)
    recommendations: list[str] = Field(default_factory=list, max_length=10)


class ExecutionEvidence(BaseModel):
    """Deterministic evidence collected from one executed test."""
    test_index: int = Field(ge=0, le=9)
    endpoint: str
    method: Literal["GET", "HEAD"]
    scenario: str
    category: TestCaseCategory
    status: Literal["PASSED", "FAILED", "ERROR"]
    expected_status: int
    actual_status_code: int | None = None
    response_time_ms: float | None = None
    assertion_results: list[AssertionExecutionResult] = Field(default_factory=list)
    error_message: str | None = None


class QAReport(BaseModel):
    """Final structured QA report produced by the Reporter Agent."""
    api_name: str
    api_version: str

    executive_summary: str

    total_tests: int = Field(ge=0)
    passed_tests: int = Field(ge=0)
    failed_tests: int = Field(ge=0)
    error_tests: int = Field(ge=0)
    skipped_tests: int = Field(default=0, ge=0)

    important_observations: list[str] = Field(default_factory=list)
    failure_analysis: list[FailureFinding] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)

    execution_evidence: list[ExecutionEvidence] = Field(default_factory=list)
