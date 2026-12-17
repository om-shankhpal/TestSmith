
from typing import Literal

from langgraph.graph import END, START, StateGraph

from app.agents.analyzer import AnalyzerService, MAX_ANALYSIS_ROUNDS
from app.agents.executor import ExecutorService
from app.agents.generator import GeneratorService
from app.agents.planner import PlannerService
from app.agents.reporter import ReporterService
from app.schemas.agents import (
    AnalysisReport,
    ExecutedTestSuite,
    GeneratedTestSuite,
    PlannerPlan,
)
from app.schemas.openapi import ParsedOpenAPISpec
from app.security.target_validator import (
    ValidatedTarget,
    validate_target_url,
)
from app.services.openapi_parser import parse_openapi_json

from app.workflows.state import TestWorkflowState


MAX_TEST_CASES = 10


class WorkflowValidationError(ValueError):
    """Raised when workflow stages produce inconsistent data."""


def create_test_workflow(
    planner: PlannerService | None = None,
    generator: GeneratorService | None = None,
    executor: ExecutorService | None = None,
    analyzer: AnalyzerService | None = None,
    reporter: ReporterService | None = None,
):
    """
    Build the TestSmith LangGraph workflow.

    Services are created lazily so importing or compiling the graph does
    not initialize Gemini. Tests can inject fake services.
    """

    services = {
        "planner": planner,
        "generator": generator,
        "executor": executor,
        "analyzer": analyzer,
        "reporter": reporter,
    }

    def get_service(name: str):
        if services[name] is None:
            factories = {
                "planner": PlannerService,
                "generator": GeneratorService,
                "executor": ExecutorService,
                "analyzer": AnalyzerService,
                "reporter": ReporterService,
            }
            services[name] = factories[name]()

        return services[name]

    def parse_spec_node(state: TestWorkflowState) -> dict:
        raw_json = state.get("raw_openapi_json")

        if not raw_json:
            raise WorkflowValidationError(
                "OpenAPI JSON input is required."
            )

        spec = parse_openapi_json(raw_json)

        if not spec.operations:
            raise WorkflowValidationError(
                "The OpenAPI document contains no supported operations."
            )

        return {"spec": spec}

    async def validate_target_node(state: TestWorkflowState) -> dict:
        target_url = state.get("target_url")

        if not target_url:
            raise WorkflowValidationError(
                "An API target URL is required."
            )

        target = await validate_target_url(target_url)

        return {"target": target}

    def planner_node(state: TestWorkflowState) -> dict:
        spec: ParsedOpenAPISpec = state["spec"]

        plan = get_service("planner").generate_plan(spec)

        return {"plan": plan}

    def generator_node(state: TestWorkflowState) -> dict:
        plan: PlannerPlan = state["plan"]
        spec: ParsedOpenAPISpec = state["spec"]

        suite = get_service("generator").generate_test_cases(
            plan,
            spec,
        )

        if not suite.test_cases:
            raise WorkflowValidationError(
                "The Generator returned an empty test suite."
            )

        if len(suite.test_cases) > MAX_TEST_CASES:
            raise WorkflowValidationError(
                "The generated suite exceeds the 10-test limit."
            )

        return {"suite": suite}

    async def executor_node(state: TestWorkflowState) -> dict:
        suite: GeneratedTestSuite = state["suite"]
        target: ValidatedTarget = state["target"]
        spec: ParsedOpenAPISpec = state["spec"]

        execution = await get_service("executor").execute_test_suite(
            suite,
            target,
            spec,
        )

        return {"execution": execution}

    def analyzer_node(state: TestWorkflowState) -> dict:
        suite: GeneratedTestSuite = state["suite"]
        execution: ExecutedTestSuite = state["execution"]
        spec: ParsedOpenAPISpec = state["spec"]

        analysis = get_service("analyzer").analyze(
            suite,
            execution,
            spec,
            analysis_round=0,
        )

        return {"analysis": analysis}

    def route_after_analysis(
        state: TestWorkflowState,
    ) -> Literal["additional_tests", "report"]:
        analysis: AnalysisReport = state["analysis"]

        if (
            analysis.request_additional_testing
            and analysis.additional_scenarios
            and analysis.analysis_round < MAX_ANALYSIS_ROUNDS
        ):
            return "additional_tests"

        return "report"

    def prepare_additional_plan_node(
        state: TestWorkflowState,
    ) -> dict:
        analysis: AnalysisReport = state["analysis"]
        original_plan: PlannerPlan = state["plan"]
        original_suite: GeneratedTestSuite = state["suite"]

        if analysis.analysis_round >= MAX_ANALYSIS_ROUNDS:
            raise WorkflowValidationError(
                "The maximum additional testing round has been used."
            )

        scenarios = analysis.additional_scenarios

        if not scenarios:
            raise WorkflowValidationError(
                "Additional testing was requested without scenarios."
            )

        if len(original_suite.test_cases) + len(scenarios) > MAX_TEST_CASES:
            raise WorkflowValidationError(
                "Additional scenarios exceed the remaining test capacity."
            )

        additional_plan = PlannerPlan(
            api_name=original_plan.api_name,
            api_version=original_plan.api_version,
            scenarios=scenarios,
        )

        return {"additional_plan": additional_plan}

    def additional_generator_node(state: TestWorkflowState) -> dict:
        plan: PlannerPlan = state["additional_plan"]
        spec: ParsedOpenAPISpec = state["spec"]

        additional_suite = get_service("generator").generate_test_cases(
            plan,
            spec,
        )

        original_suite: GeneratedTestSuite = state["suite"]

        if (
            len(original_suite.test_cases)
            + len(additional_suite.test_cases)
            > MAX_TEST_CASES
        ):
            raise WorkflowValidationError(
                "The additional generated tests exceed the 10-test limit."
            )

        return {"additional_suite": additional_suite}

    async def additional_executor_node(
        state: TestWorkflowState,
    ) -> dict:
        suite: GeneratedTestSuite = state["additional_suite"]
        target: ValidatedTarget = state["target"]
        spec: ParsedOpenAPISpec = state["spec"]

        execution = await get_service("executor").execute_test_suite(
            suite,
            target,
            spec,
        )

        return {"additional_execution": execution}

    def merge_additional_results_node(
        state: TestWorkflowState,
    ) -> dict:
        original_suite: GeneratedTestSuite = state["suite"]
        extra_suite: GeneratedTestSuite = state["additional_suite"]

        original_execution: ExecutedTestSuite = state["execution"]
        extra_execution: ExecutedTestSuite = state["additional_execution"]

        if (
            original_suite.api_name != extra_suite.api_name
            or original_suite.api_version != extra_suite.api_version
        ):
            raise WorkflowValidationError(
                "Additional tests belong to a different API."
            )

        if (
            original_execution.api_name != extra_execution.api_name
            or original_execution.api_version != extra_execution.api_version
        ):
            raise WorkflowValidationError(
                "Additional execution results belong to a different API."
            )

        combined_cases = (
            original_suite.test_cases + extra_suite.test_cases
        )

        if not 1 <= len(combined_cases) <= MAX_TEST_CASES:
            raise WorkflowValidationError(
                "The combined test suite must contain between 1 and 10 tests."
            )

        combined_results = (
            original_execution.results + extra_execution.results
        )

        if len(combined_cases) != len(combined_results):
            raise WorkflowValidationError(
                "Combined test cases and execution results do not match."
            )

        combined_suite = GeneratedTestSuite(
            api_name=original_suite.api_name,
            api_version=original_suite.api_version,
            test_cases=combined_cases,
        )

        passed = sum(
            result.status == "PASSED"
            for result in combined_results
        )
        failed = sum(
            result.status == "FAILED"
            for result in combined_results
        )
        errors = sum(
            result.status == "ERROR"
            for result in combined_results
        )

        combined_execution = ExecutedTestSuite(
            api_name=original_execution.api_name,
            api_version=original_execution.api_version,
            total_tests=len(combined_results),
            passed_tests=passed,
            failed_tests=failed,
            error_tests=errors,
            results=combined_results,
        )

        return {
            "suite": combined_suite,
            "execution": combined_execution,
        }

    def final_analysis_node(state: TestWorkflowState) -> dict:
        suite: GeneratedTestSuite = state["suite"]
        execution: ExecutedTestSuite = state["execution"]
        spec: ParsedOpenAPISpec = state["spec"]

        analysis = get_service("analyzer").analyze(
            suite,
            execution,
            spec,
            analysis_round=MAX_ANALYSIS_ROUNDS,
        )

        return {"analysis": analysis}

    def reporter_node(state: TestWorkflowState) -> dict:
        suite: GeneratedTestSuite = state["suite"]
        execution: ExecutedTestSuite = state["execution"]
        analysis: AnalysisReport = state["analysis"]

        report = get_service("reporter").generate_report(
            suite,
            execution,
            analysis,
        )

        return {"final_report": report}

    builder = StateGraph(TestWorkflowState)

    builder.add_node("parse_spec", parse_spec_node)
    builder.add_node("validate_target", validate_target_node)
    builder.add_node("planner", planner_node)
    builder.add_node("generator", generator_node)
    builder.add_node("executor", executor_node)
    builder.add_node("analyzer", analyzer_node)

    builder.add_node(
        "prepare_additional_plan",
        prepare_additional_plan_node,
    )
    builder.add_node(
        "additional_generator",
        additional_generator_node,
    )
    builder.add_node(
        "additional_executor",
        additional_executor_node,
    )
    builder.add_node(
        "merge_additional_results",
        merge_additional_results_node,
    )
    builder.add_node("final_analysis", final_analysis_node)
    builder.add_node("reporter", reporter_node)

    builder.add_edge(START, "parse_spec")
    builder.add_edge("parse_spec", "validate_target")
    builder.add_edge("validate_target", "planner")
    builder.add_edge("planner", "generator")
    builder.add_edge("generator", "executor")
    builder.add_edge("executor", "analyzer")

    builder.add_conditional_edges(
        "analyzer",
        route_after_analysis,
        {
            "additional_tests": "prepare_additional_plan",
            "report": "reporter",
        },
    )

    builder.add_edge(
        "prepare_additional_plan",
        "additional_generator",
    )
    builder.add_edge(
        "additional_generator",
        "additional_executor",
    )
    builder.add_edge(
        "additional_executor",
        "merge_additional_results",
    )
    builder.add_edge(
        "merge_additional_results",
        "final_analysis",
    )
    builder.add_edge("final_analysis", "reporter")
    builder.add_edge("reporter", END)

    return builder.compile()


async def run_test_workflow(
    raw_openapi_json: str,
    target_url: str,
) -> dict:
    """Run the complete TestSmith workflow."""

    workflow = create_test_workflow()

    return await workflow.ainvoke(
        {
            "raw_openapi_json": raw_openapi_json,
            "target_url": target_url,
        }
    )
