
import asyncio

import pytest

import app.workflows.graph as workflow_module

from app.schemas.agents import (
    AnalysisReport,
    ExecutedTestCaseResult,
    ExecutedTestSuite,
    FailureFinding,
    GeneratedTestCase,
    GeneratedTestSuite,
    PlannerPlan,
    PlannerScenario,
    QAReport,
)
from app.security.target_validator import ValidatedTarget
from app.workflows.graph import create_test_workflow


OPENAPI_JSON = """
{
  "openapi": "3.0.0",
  "info": {
    "title": "Demo API",
    "version": "1.0.0"
  },
  "servers": [
    {
      "url": "https://api.example.com"
    }
  ],
  "paths": {
    "/health": {
      "get": {
        "summary": "Health check",
        "responses": {
          "200": {
            "description": "Successful response"
          }
        }
      }
    }
  }
}
"""


def make_scenario(scenario_type="happy_path"):
    return PlannerScenario(
        operation_path="/health",
        method="GET",
        scenario_type=scenario_type,
        description=f"Test the health endpoint using {scenario_type}.",
        rationale="Verify the documented health endpoint behavior.",
        query_parameters={},
        expected_status_code=200,
        priority=1,
    )


class FakePlanner:
    def generate_plan(self, spec):
        return PlannerPlan(
            api_name=spec.title,
            api_version=spec.version,
            scenarios=[make_scenario()],
        )


class FakeGenerator:
    def generate_test_cases(self, plan, spec):
        cases = []

        for scenario in plan.scenarios:
            category = {
                "happy_path": "HAPPY_PATH",
                "boundary_value": "BOUNDARY_VALUE",
                "response_validation": "RESPONSE_VALIDATION",
            }[scenario.scenario_type]

            cases.append(
                GeneratedTestCase(
                    endpoint=scenario.operation_path,
                    method=scenario.method,
                    scenario=scenario.description,
                    category=category,
                    query_parameters=scenario.query_parameters,
                    expected_status=scenario.expected_status_code or 200,
                    assertions=[],
                )
            )

        return GeneratedTestSuite(
            api_name=plan.api_name,
            api_version=plan.api_version,
            test_cases=cases,
        )


class FakeExecutor:
    def __init__(self, fail_first_call=False):
        self.calls = 0
        self.fail_first_call = fail_first_call

    async def execute_test_suite(self, suite, target, spec):
        self.calls += 1

        results = []

        for case in suite.test_cases:
            status = (
                "FAILED"
                if self.fail_first_call and self.calls == 1
                else "PASSED"
            )

            results.append(
                ExecutedTestCaseResult(
                    endpoint=case.endpoint,
                    method=case.method,
                    scenario=case.scenario,
                    category=case.category,
                    status=status,
                    expected_status=case.expected_status,
                    actual_status_code=(
                        500 if status == "FAILED" else 200
                    ),
                    response_time_ms=10.0,
                    error_message=(
                        "Unexpected server response"
                        if status == "FAILED"
                        else None
                    ),
                )
            )

        passed = sum(result.status == "PASSED" for result in results)
        failed = sum(result.status == "FAILED" for result in results)
        errors = sum(result.status == "ERROR" for result in results)

        return ExecutedTestSuite(
            api_name=suite.api_name,
            api_version=suite.api_version,
            total_tests=len(results),
            passed_tests=passed,
            failed_tests=failed,
            error_tests=errors,
            results=results,
        )


class FakeAnalyzer:
    def __init__(self, request_additional=False):
        self.calls = 0
        self.request_additional = request_additional

    def analyze(self, suite, execution, spec, analysis_round=0):
        self.calls += 1

        findings = []

        for index, result in enumerate(execution.results):
            if result.status in {"FAILED", "ERROR"}:
                findings.append(
                    FailureFinding(
                        test_index=index,
                        endpoint=result.endpoint,
                        method=result.method,
                        status=result.status,
                        observed_evidence=[
                            "The test did not receive the expected status."
                        ],
                        possible_explanation="The endpoint returned an unexpected response.",
                        recommendation="Inspect the endpoint response.",
                    )
                )

        additional_scenarios = []

        if (
            self.request_additional
            and analysis_round == 0
        ):
            additional_scenarios = [
                make_scenario("boundary_value")
            ]

        return AnalysisReport(
            api_name=suite.api_name,
            api_version=suite.api_version,
            analysis_round=analysis_round,
            total_analyzed=len(findings),
            summary="Fake analysis for workflow testing.",
            findings=findings,
            additional_scenarios=additional_scenarios,
            request_additional_testing=bool(additional_scenarios),
        )


class FakeReporter:
    def generate_report(self, suite, execution, analysis=None):
        return QAReport(
            api_name=suite.api_name,
            api_version=suite.api_version,
            executive_summary="Workflow integration test completed.",
            total_tests=execution.total_tests,
            passed_tests=execution.passed_tests,
            failed_tests=execution.failed_tests,
            error_tests=execution.error_tests,
            failure_analysis=analysis.findings if analysis else [],
        )


@pytest.fixture
def fake_target(monkeypatch):
    async def fake_validate_target_url(url):
        assert url == "https://api.example.com"

        return ValidatedTarget(
            url=url,
            hostname="api.example.com",
            port=443,
            resolved_addresses=("93.184.216.34",),
        )

    monkeypatch.setattr(
        workflow_module,
        "validate_target_url",
        fake_validate_target_url,
    )


def run_workflow(workflow):
    return asyncio.run(
        workflow.ainvoke(
            {
                "raw_openapi_json": OPENAPI_JSON,
                "target_url": "https://api.example.com",
            }
        )
    )


def test_workflow_completes_without_additional_testing(fake_target):
    executor = FakeExecutor()
    analyzer = FakeAnalyzer(request_additional=False)

    workflow = create_test_workflow(
        planner=FakePlanner(),
        generator=FakeGenerator(),
        executor=executor,
        analyzer=analyzer,
        reporter=FakeReporter(),
    )

    result = run_workflow(workflow)

    assert result["final_report"].total_tests == 1
    assert result["final_report"].passed_tests == 1
    assert result["final_report"].failed_tests == 0

    assert executor.calls == 1
    assert analyzer.calls == 1


def test_workflow_executes_and_merges_additional_testing(fake_target):
    executor = FakeExecutor(fail_first_call=True)
    analyzer = FakeAnalyzer(request_additional=True)

    workflow = create_test_workflow(
        planner=FakePlanner(),
        generator=FakeGenerator(),
        executor=executor,
        analyzer=analyzer,
        reporter=FakeReporter(),
    )

    result = run_workflow(workflow)

    report = result["final_report"]

    assert report.total_tests == 2
    assert report.passed_tests == 1
    assert report.failed_tests == 1

    assert len(report.failure_analysis) == 1
    assert report.failure_analysis[0].test_index == 0

    assert executor.calls == 2
    assert analyzer.calls == 2

    assert result["analysis"].analysis_round == 1
    assert len(result["suite"].test_cases) == 2
    assert len(result["execution"].results) == 2
