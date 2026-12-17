from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.database import get_engine
from app.models import AgentActivity, TestCase, TestResult, TestRun
from app.models.enums import (
    AgentActivityStatus,
    TestRunStatus,
)
from app.schemas.agents import (
    ExecutedTestCaseResult,
    ExecutedTestSuite,
    GeneratedTestCase,
    GeneratedTestSuite,
    QAReport,
)
from app.services.run_persistence import (
    create_pending_run,
    persist_completed_run,
)


def make_smoke_test_state():
    test_case = GeneratedTestCase(
        endpoint="/health",
        method="GET",
        scenario="Verify the health endpoint returns success.",
        category="HAPPY_PATH",
        query_parameters={},
        expected_status=200,
        assertions=[],
    )

    suite = GeneratedTestSuite(
        api_name="TestSmith Neon Smoke Test",
        api_version="1.0.0",
        test_cases=[test_case],
    )

    result = ExecutedTestCaseResult(
        endpoint="/health",
        method="GET",
        scenario=test_case.scenario,
        category="HAPPY_PATH",
        status="PASSED",
        expected_status=200,
        actual_status_code=200,
        response_time_ms=12.5,
        response_body='{"status":"ok"}',
        response_json={"status": "ok"},
        response_headers={"content-type": "application/json"},
        assertion_results=[],
        error_message=None,
    )

    execution = ExecutedTestSuite(
        api_name="TestSmith Neon Smoke Test",
        api_version="1.0.0",
        total_tests=1,
        passed_tests=1,
        failed_tests=0,
        error_tests=0,
        results=[result],
    )

    report = QAReport(
        api_name="TestSmith Neon Smoke Test",
        api_version="1.0.0",
        executive_summary="Neon persistence smoke test passed.",
        total_tests=1,
        passed_tests=1,
        failed_tests=0,
        error_tests=0,
        skipped_tests=0,
        important_observations=[],
        failure_analysis=[],
        recommendations=[],
        execution_evidence=[],
    )

    return {
        "suite": suite,
        "execution": execution,
        "final_report": report,
    }


def cleanup_run(run_id: UUID):
    """Delete only the records created by this smoke test."""

    engine = get_engine()

    with Session(engine) as session:
        try:
            case_ids = select(TestCase.id).where(
                TestCase.test_run_id == run_id
            )

            session.execute(
                delete(TestResult).where(
                    TestResult.test_case_id.in_(case_ids)
                )
            )

            session.execute(
                delete(TestCase).where(
                    TestCase.test_run_id == run_id
                )
            )

            session.execute(
                delete(AgentActivity).where(
                    AgentActivity.test_run_id == run_id
                )
            )

            session.execute(
                delete(TestRun).where(TestRun.id == run_id)
            )

            session.commit()
        except Exception:
            session.rollback()
            raise


def main():
    engine = get_engine()

    # Confirm that the configured database is reachable.
    with engine.connect() as connection:
        connection.exec_driver_sql("SELECT 1")

    print("Neon connection: OK")

    run_id = None

    try:
        run_id = create_pending_run(
            "https://smoke-test.example.com"
        )

        print("Created temporary run:", run_id)

        state = make_smoke_test_state()
        persist_completed_run(run_id, state)

        with Session(engine) as session:
            run = session.scalar(
                select(TestRun).where(TestRun.id == run_id)
            )

            assert run is not None
            assert run.status == TestRunStatus.COMPLETED
            assert run.total_tests == 1
            assert run.passed_tests == 1
            assert run.report is not None

            cases = session.scalars(
                select(TestCase).where(
                    TestCase.test_run_id == run_id
                )
            ).all()

            activities = session.scalars(
                select(AgentActivity).where(
                    AgentActivity.test_run_id == run_id
                )
            ).all()

            assert len(cases) == 1
            assert cases[0].endpoint == "/health"

            results = session.scalars(
                select(TestResult).where(
                    TestResult.test_case_id == cases[0].id
                )
            ).all()

            assert len(results) == 1
            assert results[0].actual_status_code == 200
            assert len(activities) == 5
            assert all(
                activity.status == AgentActivityStatus.COMPLETED
                for activity in activities
            )

        print("Run record: OK")
        print("Test case and result relationships: OK")
        print("QA report JSON persistence: OK")
        print("Five agent activity records: OK")
        print("\nNEON PERSISTENCE SMOKE TEST PASSED")

    finally:
        if run_id is not None:
            cleanup_run(run_id)
            print("Temporary smoke-test records cleaned up.")


if __name__ == "__main__":
    main()
