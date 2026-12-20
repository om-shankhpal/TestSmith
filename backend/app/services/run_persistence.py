from collections import Counter
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_engine
from app.models import (
    AgentActivity,
    TestCase,
    TestResult,
    TestRun,
)
from app.models.enums import (
    AgentActivityStatus,
    TestCaseStatus,
    TestResultStatus,
    TestRunStatus,
)
from app.schemas.agents import QAReport


AGENT_NAMES = [
    "Planner",
    "Generator",
    "Executor",
    "Analyzer",
    "Reporter",
]

class ActiveRunExistsError(Exception):
    """Raised when another test run is already active."""

def _now() -> datetime:
    return datetime.now(timezone.utc)


def _status_value(value) -> str:
    return value.value if hasattr(value, "value") else str(value)


def create_pending_run(target_url: str) -> UUID:
    """Create a run only when no other run is active."""

    with Session(get_engine()) as session:
        run = TestRun(
            api_name="API analysis",
            base_url=target_url,
            status=TestRunStatus.PENDING,
        )

        session.add(run)

        try:
            session.commit()
        except IntegrityError as exc:
            session.rollback()

            constraint_name = getattr(
                getattr(exc.orig, "diag", None),
                "constraint_name",
                None,
            )

            if (
                constraint_name == "uq_test_runs_single_active"
                or "uq_test_runs_single_active" in str(exc.orig)
            ):
                raise ActiveRunExistsError(
                    "Another test run is already active."
                ) from exc

            raise

        session.refresh(run)

        run_id = run.id
        run.status = TestRunStatus.RUNNING
        session.commit()

        return run_id


def mark_run_failed(run_id: UUID, error: str) -> None:
    """Mark a running workflow as failed without overwriting completion."""

    with Session(get_engine()) as session:
        run = session.get(TestRun, run_id)

        if run is None or run.status != TestRunStatus.RUNNING:
            return

        run.status = TestRunStatus.FAILED
        run.error = error[:5000]
        run.completed_at = _now()

        session.commit()


def _validate_workflow_state(
    report: QAReport,
    suite,
    execution,
) -> None:
    """Reject inconsistent workflow output before writing anything."""

    if len(suite.test_cases) != len(execution.results):
        raise ValueError(
            "The final test cases and execution results do not match."
        )

    if execution.total_tests != len(execution.results):
        raise ValueError(
            "The execution total does not match its result count."
        )

    actual_counts = Counter(
        _status_value(result.status)
        for result in execution.results
    )

    expected_counts = {
        "PASSED": execution.passed_tests,
        "FAILED": execution.failed_tests,
        "ERROR": execution.error_tests,
    }

    for status, expected_count in expected_counts.items():
        if actual_counts.get(status, 0) != expected_count:
            raise ValueError(
                f"The execution {status} counter does not match its results."
            )

    if sum(expected_counts.values()) != execution.total_tests:
        raise ValueError(
            "The execution status counters do not add up to its total."
        )

    if (
        report.total_tests != execution.total_tests
        or report.passed_tests != execution.passed_tests
        or report.failed_tests != execution.failed_tests
        or report.error_tests != execution.error_tests
    ):
        raise ValueError(
            "The final report counters do not match execution results."
        )

    if (
        report.api_name != suite.api_name
        or report.api_version != suite.api_version
        or execution.api_name != suite.api_name
        or execution.api_version != suite.api_version
    ):
        raise ValueError(
            "The API metadata does not match across workflow outputs."
        )

    for test_case, result in zip(
        suite.test_cases,
        execution.results,
        strict=True,
    ):
        if (
            test_case.endpoint != result.endpoint
            or test_case.method != result.method
            or test_case.scenario != result.scenario
            or test_case.category != result.category
            or test_case.expected_status != result.expected_status
        ):
            raise ValueError(
                "A test case does not match its execution result."
            )


def persist_completed_run(
    run_id: UUID,
    state: dict,
) -> None:
    """
    Persist the final combined workflow output atomically.

    Uses the merged suite and execution because LangGraph may
    include an additional testing round in those values.
    """

    report: QAReport = state["final_report"]
    suite = state["suite"]
    execution = state["execution"]

    _validate_workflow_state(report, suite, execution)

    with Session(get_engine()) as session:
        try:
            run = session.get(TestRun, run_id)

            if run is None:
                raise ValueError("The test run no longer exists.")

            if run.status != TestRunStatus.RUNNING:
                raise ValueError("The test run is not in RUNNING state.")

            run.api_name = report.api_name
            run.total_tests = report.total_tests
            run.passed_tests = report.passed_tests
            run.failed_tests = report.failed_tests
            run.report = report.model_dump(mode="json")

            for test_case, result in zip(
                suite.test_cases,
                execution.results,
                strict=True,
            ):
                database_case = TestCase(
                    test_run_id=run_id,
                    endpoint=test_case.endpoint,
                    method=test_case.method,
                    scenario=test_case.scenario,
                    category=test_case.category,
                    status=TestCaseStatus.COMPLETED,
                    query_parameters=test_case.query_parameters,
                    expected_status=test_case.expected_status,
                    assertions=[
                        assertion.model_dump(mode="json")
                        for assertion in test_case.assertions
                    ],
                )

                session.add(database_case)
                session.flush()

                database_result = TestResult(
                    test_case_id=database_case.id,
                    status=TestResultStatus(
                        _status_value(result.status)
                    ),
                    actual_status_code=result.actual_status_code,
                    response_time_ms=result.response_time_ms,
                    response_body=result.response_body,
                    response_json=result.response_json,
                    response_headers=result.response_headers,
                    assertion_results=[
                        assertion.model_dump(mode="json")
                        for assertion in result.assertion_results
                    ],
                    error_message=result.error_message,
                )

                session.add(database_result)

            # These represent recorded completion, not live progress.
            for agent_name in AGENT_NAMES:
                session.add(
                    AgentActivity(
                        test_run_id=run_id,
                        agent_name=agent_name,
                        activity_message=(
                            f"{agent_name} completed successfully."
                        ),
                        status=AgentActivityStatus.COMPLETED,
                    )
                )

            run.status = TestRunStatus.COMPLETED
            run.completed_at = _now()

            session.commit()

        except Exception:
            session.rollback()
            raise
