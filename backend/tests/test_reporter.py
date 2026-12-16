
import pytest

from app.agents.reporter import (
    ReporterService,
    ReporterValidationError,
    build_execution_evidence,
    validate_report_inputs,
)
from app.schemas.agents import (
    AnalysisReport,
    ExecutedTestCaseResult,
    ExecutedTestSuite,
    FailureFinding,
    GeneratedTestCase,
    GeneratedTestSuite,
    ReporterDraft,
)


def make_test_suite():
    test_case = GeneratedTestCase(
        endpoint="/health",
        method="GET",
        scenario="Check API health",
        category="HAPPY_PATH",
        query_parameters={},
        expected_status=200,
        assertions=[],
    )

    return GeneratedTestSuite(
        api_name="Demo API",
        api_version="1.0.0",
        test_cases=[test_case],
    )


def make_execution(status="PASSED"):
    result = ExecutedTestCaseResult(
        endpoint="/health",
        method="GET",
        scenario="Check API health",
        category="HAPPY_PATH",
        status=status,
        expected_status=200,
        actual_status_code=200 if status == "PASSED" else 500,
        response_time_ms=25.5,
        assertion_results=[],
        error_message=None,
    )

    return ExecutedTestSuite(
        api_name="Demo API",
        api_version="1.0.0",
        total_tests=1,
        passed_tests=1 if status == "PASSED" else 0,
        failed_tests=1 if status == "FAILED" else 0,
        error_tests=1 if status == "ERROR" else 0,
        results=[result],
    )


def make_analysis():
    return AnalysisReport(
        api_name="Demo API",
        api_version="1.0.0",
        analysis_round=0,
        total_analyzed=1,
        summary="The API returned an unexpected response.",
        findings=[
            FailureFinding(
                test_index=0,
                endpoint="/health",
                method="GET",
                status="FAILED",
                observed_evidence=[
                    "Expected HTTP 200 but received HTTP 500."
                ],
                possible_explanation=(
                    "The endpoint may have encountered a server-side error."
                ),
                recommendation="Inspect the endpoint and server logs.",
            )
        ],
        additional_scenarios=[],
        request_additional_testing=False,
    )


def make_draft():
    return ReporterDraft(
        executive_summary=(
            "The API test run completed and identified an unexpected response."
        ),
        important_observations=[
            "The health endpoint returned an unexpected HTTP status."
        ],
        recommendations=[
            "Inspect the health endpoint implementation."
        ],
    )


class FakeReporterModel:
    def __init__(self, response=None):
        self.response = response or make_draft()
        self.calls = 0
        self.last_messages = None

    def invoke(self, messages):
        self.calls += 1
        self.last_messages = messages
        return self.response


def test_report_generation_with_successful_execution():
    suite = make_test_suite()
    execution = make_execution("PASSED")
    model = FakeReporterModel()

    report = ReporterService(model=model).generate_report(
        suite=suite,
        execution=execution,
    )

    assert report.api_name == "Demo API"
    assert report.api_version == "1.0.0"
    assert report.total_tests == 1
    assert report.passed_tests == 1
    assert report.failed_tests == 0
    assert report.error_tests == 0
    assert report.skipped_tests == 0
    assert report.executive_summary == make_draft().executive_summary
    assert model.calls == 1


def test_report_contains_deterministic_execution_evidence():
    execution = make_execution("PASSED")

    evidence = build_execution_evidence(execution)

    assert len(evidence) == 1
    assert evidence[0].test_index == 0
    assert evidence[0].endpoint == "/health"
    assert evidence[0].method == "GET"
    assert evidence[0].status == "PASSED"
    assert evidence[0].expected_status == 200
    assert evidence[0].actual_status_code == 200
    assert evidence[0].response_time_ms == 25.5


def test_report_includes_failure_analysis():
    suite = make_test_suite()
    execution = make_execution("FAILED")
    analysis = make_analysis()
    model = FakeReporterModel()

    report = ReporterService(model=model).generate_report(
        suite=suite,
        execution=execution,
        analysis=analysis,
    )

    assert report.failed_tests == 1
    assert len(report.failure_analysis) == 1
    assert report.failure_analysis[0].test_index == 0
    assert report.failure_analysis[0].status == "FAILED"
    assert model.calls == 1


def test_failure_without_analysis_is_rejected():
    suite = make_test_suite()
    execution = make_execution("FAILED")

    with pytest.raises(
        ReporterValidationError,
        match="Failure analysis is required",
    ):
        validate_report_inputs(suite, execution, None)


def test_error_without_analysis_is_rejected():
    suite = make_test_suite()
    execution = make_execution("ERROR")

    with pytest.raises(
        ReporterValidationError,
        match="Failure analysis is required",
    ):
        validate_report_inputs(suite, execution, None)


def test_analysis_from_different_api_is_rejected():
    suite = make_test_suite()
    execution = make_execution("FAILED")
    analysis = make_analysis()
    analysis.api_name = "Another API"

    with pytest.raises(
        ReporterValidationError,
        match="different API",
    ):
        validate_report_inputs(suite, execution, analysis)


def test_analysis_round_above_limit_is_rejected():
    suite = make_test_suite()
    execution = make_execution("FAILED")
    analysis = make_analysis()
    analysis.analysis_round = 2

    with pytest.raises(
        ReporterValidationError,
        match="analysis round limit",
    ):
        validate_report_inputs(suite, execution, analysis)


def test_mismatched_failure_finding_is_rejected():
    suite = make_test_suite()
    execution = make_execution("FAILED")
    analysis = make_analysis()
    analysis.findings[0].endpoint = "/another-endpoint"

    with pytest.raises(
        ReporterValidationError,
        match="does not match its execution result",
    ):
        validate_report_inputs(suite, execution, analysis)


def test_missing_failure_finding_is_rejected():
    suite = make_test_suite()
    execution = make_execution("FAILED")
    analysis = make_analysis()
    analysis.findings = []
    analysis.total_analyzed = 0

    with pytest.raises(
        ReporterValidationError,
        match="does not match the unsuccessful test results",
    ):
        validate_report_inputs(suite, execution, analysis)


def test_inconsistent_execution_counters_are_rejected():
    suite = make_test_suite()
    execution = make_execution("PASSED")
    execution.passed_tests = 0

    with pytest.raises(
        ReporterValidationError,
        match="summary counters",
    ):
        validate_report_inputs(suite, execution, None)


def test_mismatched_execution_scenario_is_rejected():
    suite = make_test_suite()
    execution = make_execution("PASSED")
    execution.results[0].scenario = "Different scenario"

    with pytest.raises(
        ReporterValidationError,
        match="does not match its test case",
    ):
        validate_report_inputs(suite, execution, None)


def test_invalid_execution_does_not_call_model():
    suite = make_test_suite()
    execution = make_execution("PASSED")
    execution.passed_tests = 0
    model = FakeReporterModel()

    with pytest.raises(ReporterValidationError):
        ReporterService(model=model).generate_report(
            suite=suite,
            execution=execution,
        )

    assert model.calls == 0


def test_reporter_uses_injected_model_once():
    suite = make_test_suite()
    execution = make_execution("PASSED")
    model = FakeReporterModel()

    ReporterService(model=model).generate_report(
        suite=suite,
        execution=execution,
    )

    assert model.calls == 1
    assert model.last_messages is not None
    assert len(model.last_messages) == 2
