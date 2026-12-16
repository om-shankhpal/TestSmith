from types import SimpleNamespace

import pytest

from app.agents.analyzer import (
    AnalyzerService,
    AnalyzerValidationError,
    validate_analyzer_draft,
)
from app.schemas.agents import (
    AnalyzerDraft,
    AnalyzerFindingDraft,
    ExecutedTestCaseResult,
    ExecutedTestSuite,
    GeneratedTestCase,
    GeneratedTestSuite,
    PlannerScenario,
)


class FakeOperation:
    def __init__(self, parameters=None):
        self.path = "/health"
        self.method = "GET"
        self.parameters = parameters or []
        self.responses = [
            SimpleNamespace(status_code="200")
        ]

    def model_dump(self, mode="python"):
        return {
            "path": self.path,
            "method": self.method,
            "parameters": [
                {
                    "name": parameter.name,
                    "schema_type": parameter.schema_type,
                    "required": parameter.required,
                    "enum": parameter.enum,
                }
                for parameter in self.parameters
            ],
            "responses": [{"status_code": "200"}],
        }


def make_spec(with_enum=False):
    parameters = []

    if with_enum:
        parameters.append(
            SimpleNamespace(
                name="mode",
                schema_type="string",
                required=False,
                enum=["fast", "safe"],
            )
        )

    return SimpleNamespace(
        title="Demo API",
        version="1.0.0",
        operations=[FakeOperation(parameters)],
    )


def make_case(endpoint="/health", query_parameters=None):
    return GeneratedTestCase(
        endpoint=endpoint,
        method="GET",
        scenario="Check API health",
        category="HAPPY_PATH",
        query_parameters=query_parameters or {},
        expected_status=200,
        assertions=[],
    )


def make_suite(cases=None):
    return GeneratedTestSuite(
        api_name="Demo API",
        api_version="1.0.0",
        test_cases=cases or [make_case()],
    )


def make_result(
    status="FAILED",
    endpoint="/health",
    actual_status_code=500,
    expected_status=200,
    assertion_results=None,
):
    return ExecutedTestCaseResult(
        endpoint=endpoint,
        method="GET",
        scenario="Check API health",
        category="HAPPY_PATH",
        status=status,
        expected_status=expected_status,
        actual_status_code=actual_status_code,
        response_time_ms=25.5,
        response_json=None,
        assertion_results=assertion_results or [],
        error_message=(
            "Connection failed" if status == "ERROR" else None
        ),
    )


def make_execution(results=None):
    results = results or [make_result()]

    return ExecutedTestSuite(
        api_name="Demo API",
        api_version="1.0.0",
        total_tests=len(results),
        passed_tests=sum(r.status == "PASSED" for r in results),
        failed_tests=sum(r.status == "FAILED" for r in results),
        error_tests=sum(r.status == "ERROR" for r in results),
        results=results,
    )


def make_draft(
    findings=None,
    additional_scenarios=None,
    request_additional_testing=False,
):
    return AnalyzerDraft(
        summary="The failed test requires further investigation.",
        findings=findings or [
            AnalyzerFindingDraft(
                test_index=0,
                possible_explanation=(
                    "The API may be returning an unexpected server response."
                ),
                recommendation=(
                    "Inspect the endpoint implementation and server logs."
                ),
            )
        ],
        additional_scenarios=additional_scenarios or [],
        request_additional_testing=request_additional_testing,
    )


class FakeModel:
    def __init__(self, response):
        self.response = response
        self.calls = 0

    def invoke(self, messages):
        self.calls += 1
        return self.response


def test_analyzer_returns_validated_failure_finding():
    suite = make_suite()
    execution = make_execution()
    draft = make_draft()

    report = validate_analyzer_draft(
        draft=draft,
        suite=suite,
        execution=execution,
        spec=make_spec(),
        analysis_round=0,
    )

    assert report.total_analyzed == 1
    assert report.findings[0].test_index == 0
    assert report.findings[0].status == "FAILED"
    assert any(
        "Expected HTTP status 200; actual HTTP status 500."
        in evidence
        for evidence in report.findings[0].observed_evidence
    )


def test_analyzer_handles_execution_errors():
    suite = make_suite()
    execution = make_execution([
        make_result(
            status="ERROR",
            actual_status_code=None,
        )
    ])

    report = validate_analyzer_draft(
        make_draft(),
        suite,
        execution,
        make_spec(),
        0,
    )

    assert report.findings[0].status == "ERROR"
    assert any(
        "Execution error: Connection failed" in evidence
        for evidence in report.findings[0].observed_evidence
    )


def test_analyzer_requires_one_finding_per_failed_test():
    suite = make_suite([
        make_case(),
        make_case(endpoint="/health"),
    ])
    execution = make_execution([
        make_result(),
        make_result(),
    ])

    with pytest.raises(AnalyzerValidationError):
        validate_analyzer_draft(
            make_draft(),
            suite,
            execution,
            make_spec(),
            0,
        )


def test_analyzer_rejects_duplicate_findings():
    suite = make_suite()
    execution = make_execution()

    duplicate = AnalyzerFindingDraft(
        test_index=0,
        possible_explanation="A possible server-side issue.",
        recommendation="Inspect the server logs.",
    )

    draft = make_draft(findings=[
        duplicate,
        duplicate,
    ])

    with pytest.raises(AnalyzerValidationError):
        validate_analyzer_draft(
            draft,
            suite,
            execution,
            make_spec(),
            0,
        )


def test_analyzer_rejects_finding_for_successful_test():
    suite = make_suite()
    execution = make_execution([
        make_result(status="PASSED", actual_status_code=200)
    ])

    with pytest.raises(AnalyzerValidationError):
        validate_analyzer_draft(
            make_draft(),
            suite,
            execution,
            make_spec(),
            0,
        )


def test_analyzer_rejects_inconsistent_execution_counters():
    suite = make_suite()
    execution = make_execution()
    execution.failed_tests = 0

    with pytest.raises(AnalyzerValidationError):
        validate_analyzer_draft(
            make_draft(),
            suite,
            execution,
            make_spec(),
            0,
        )


def test_analyzer_rejects_mismatched_test_case_evidence():
    suite = make_suite()
    execution = make_execution([
        make_result(endpoint="/different")
    ])

    with pytest.raises(AnalyzerValidationError):
        validate_analyzer_draft(
            make_draft(),
            suite,
            execution,
            make_spec(),
            0,
        )


def test_analyzer_rejects_mismatched_api_metadata():
    suite = make_suite()
    execution = make_execution()
    execution.api_name = "Different API"

    with pytest.raises(AnalyzerValidationError):
        validate_analyzer_draft(
            make_draft(),
            suite,
            execution,
            make_spec(),
            0,
        )


def test_analyzer_accepts_documented_additional_scenario():
    suite = make_suite()
    execution = make_execution()

    scenario = PlannerScenario(
        operation_path="/health",
        method="GET",
        scenario_type="boundary_value",
        description="Check the safe mode response.",
        rationale="The failed health operation documents an enum parameter.",
        query_parameters={"mode": "safe"},
        expected_status_code=200,
        priority=2,
    )

    draft = make_draft(
        additional_scenarios=[scenario],
        request_additional_testing=True,
    )

    report = validate_analyzer_draft(
        draft,
        suite,
        execution,
        make_spec(with_enum=True),
        0,
    )

    assert report.request_additional_testing is True
    assert len(report.additional_scenarios) == 1
    assert report.additional_scenarios[0].query_parameters == {
        "mode": "safe"
    }


def test_analyzer_rejects_undocumented_additional_operation():
    suite = make_suite()
    execution = make_execution()

    scenario = PlannerScenario(
        operation_path="/admin",
        method="GET",
        scenario_type="happy_path",
        description="Check an undocumented operation.",
        rationale="This operation might provide additional information.",
        query_parameters={},
        expected_status_code=200,
        priority=2,
    )

    draft = make_draft(
        additional_scenarios=[scenario],
        request_additional_testing=True,
    )

    with pytest.raises(AnalyzerValidationError):
        validate_analyzer_draft(
            draft,
            suite,
            execution,
            make_spec(),
            0,
        )


def test_analyzer_rejects_scenario_unrelated_to_failed_operation():
    suite = make_suite()
    execution = make_execution()

    scenario = PlannerScenario(
        operation_path="/other",
        method="GET",
        scenario_type="happy_path",
        description="Check another operation.",
        rationale="This might provide additional coverage.",
        query_parameters={},
        expected_status_code=200,
        priority=2,
    )

    spec = SimpleNamespace(
        title="Demo API",
        version="1.0.0",
        operations=[
            FakeOperation(),
            SimpleNamespace(
                path="/other",
                method="GET",
                parameters=[],
                responses=[SimpleNamespace(status_code="200")],
                model_dump=lambda mode="python": {
                    "path": "/other",
                    "method": "GET",
                    "parameters": [],
                    "responses": [{"status_code": "200"}],
                },
            ),
        ],
    )

    draft = make_draft(
        additional_scenarios=[scenario],
        request_additional_testing=True,
    )

    with pytest.raises(AnalyzerValidationError):
        validate_analyzer_draft(
            draft,
            suite,
            execution,
            spec,
            0,
        )


def test_analyzer_rejects_duplicate_existing_scenario():
    suite = make_suite()
    execution = make_execution()

    scenario = PlannerScenario(
        operation_path="/health",
        method="GET",
        scenario_type="happy_path",
        description="Repeat the same health check.",
        rationale="This is already covered by the existing test.",
        query_parameters={},
        expected_status_code=200,
        priority=2,
    )

    draft = make_draft(
        additional_scenarios=[scenario],
        request_additional_testing=True,
    )

    with pytest.raises(AnalyzerValidationError):
        validate_analyzer_draft(
            draft,
            suite,
            execution,
            make_spec(),
            0,
        )


def test_analyzer_rejects_additional_testing_after_limit():
    suite = make_suite()
    execution = make_execution()

    scenario = PlannerScenario(
        operation_path="/health",
        method="GET",
        scenario_type="happy_path",
        description="Check another documented health behavior.",
        rationale="This is intended as another testing round.",
        query_parameters={},
        expected_status_code=200,
        priority=2,
    )

    draft = make_draft(
        additional_scenarios=[scenario],
        request_additional_testing=True,
    )

    with pytest.raises(AnalyzerValidationError):
        validate_analyzer_draft(
            draft,
            suite,
            execution,
            make_spec(),
            1,
        )


def test_analyzer_rejects_more_than_ten_total_test_cases():
    suite = make_suite([
        make_case() for _ in range(10)
    ])
    execution = make_execution([
        make_result() for _ in range(10)
    ])

    scenario = PlannerScenario(
        operation_path="/health",
        method="GET",
        scenario_type="happy_path",
        description="Add another health check.",
        rationale="This would exceed the total test-case limit.",
        query_parameters={},
        expected_status_code=200,
        priority=2,
    )

    draft = make_draft(
        findings=[
            AnalyzerFindingDraft(
                test_index=index,
                possible_explanation="A possible server-side issue.",
                recommendation="Inspect the server logs.",
            )
            for index in range(10)
        ],
        additional_scenarios=[scenario],
        request_additional_testing=True,
    )

    with pytest.raises(AnalyzerValidationError):
        validate_analyzer_draft(
            draft,
            suite,
            execution,
            make_spec(),
            0,
        )


def test_analyzer_requires_scenarios_when_requesting_more_testing():
    suite = make_suite()
    execution = make_execution()

    draft = make_draft(
        additional_scenarios=[],
        request_additional_testing=True,
    )

    with pytest.raises(AnalyzerValidationError):
        validate_analyzer_draft(
            draft,
            suite,
            execution,
            make_spec(),
            0,
        )


def test_analyzer_does_not_call_model_when_every_test_passes():
    suite = make_suite()
    execution = make_execution([
        make_result(status="PASSED", actual_status_code=200)
    ])
    model = FakeModel(None)

    report = AnalyzerService(model=model).analyze(
        suite,
        execution,
        make_spec(),
    )

    assert report.total_analyzed == 0
    assert report.findings == []
    assert report.request_additional_testing is False
    assert model.calls == 0


def test_analyzer_service_uses_injected_model():
    suite = make_suite()
    execution = make_execution()
    model = FakeModel(make_draft())

    report = AnalyzerService(model=model).analyze(
        suite,
        execution,
        make_spec(),
    )

    assert report.total_analyzed == 1
    assert report.findings[0].status == "FAILED"
    assert model.calls == 1


def test_analyzer_rejects_invalid_analysis_round():
    with pytest.raises(AnalyzerValidationError):
        AnalyzerService(model=FakeModel(make_draft())).analyze(
            make_suite(),
            make_execution(),
            make_spec(),
            analysis_round=2,
        )


def test_analyzer_rejects_inconsistent_execution_before_model_call():
    suite = make_suite()
    execution = make_execution()
    execution.failed_tests = 0

    model = FakeModel(make_draft())

    with pytest.raises(AnalyzerValidationError):
        AnalyzerService(model=model).analyze(
            suite,
            execution,
            make_spec(),
        )

    assert model.calls == 0