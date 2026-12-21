import asyncio
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.models import TestRun as TestRunModel
from app.models.enums import TestRunStatus as TestRunStatusEnum
from app.schemas.agents import (
    ExecutedTestCaseResult,
    ExecutedTestSuite,
    GeneratedTestCase,
    GeneratedTestSuite,
    QAReport,
)
import app.api.routes.runs as runs_module
import app.services.run_persistence as persistence_module
from app.main import app
from app.security.auth import require_authenticated_user

# These imported SQLAlchemy classes are models, not pytest test classes.
TestRunModel.__test__ = False
TestRunStatusEnum.__test__ = False


# SQLite-only support for PostgreSQL JSONB columns in tests.
@compiles(JSONB, "sqlite")
def compile_jsonb_for_sqlite(type_, compiler, **kwargs):
    return "JSON"


@pytest.fixture
def test_engine():
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(engine)

    yield engine

    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def database(test_engine, monkeypatch):
    monkeypatch.setitem(
        app.dependency_overrides,
        require_authenticated_user,
        lambda: None,
    )
    monkeypatch.setattr(
        persistence_module,
        "get_engine",
        lambda: test_engine,
    )
    monkeypatch.setattr(
        runs_module,
        "get_engine",
        lambda: test_engine,
    )

    return test_engine


def make_workflow_state():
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
        api_name="Demo API",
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
        api_name="Demo API",
        api_version="1.0.0",
        total_tests=1,
        passed_tests=1,
        failed_tests=0,
        error_tests=0,
        results=[result],
    )

    report = QAReport(
        api_name="Demo API",
        api_version="1.0.0",
        executive_summary="The API health check passed.",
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


async def send_request(method, path, **kwargs):
    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        return await client.request(method, path, **kwargs)


def test_create_run_persists_completed_workflow(database, monkeypatch):
    state = make_workflow_state()

    async def fake_workflow(raw_openapi_json, target_url):
        return state

    monkeypatch.setattr(
        runs_module,
        "run_test_workflow",
        fake_workflow,
    )

    response = asyncio.run(
        send_request(
            "POST",
            "/api/runs",
            json={
                "raw_openapi_json": '{"openapi":"3.0.0"}',
                "target_url": "https://api.example.com",
            },
        )
    )

    assert response.status_code == 200

    body = response.json()

    assert body["api_name"] == "Demo API"
    assert body["status"] == "COMPLETED"
    assert body["error"] is None

    with Session(database) as session:
        run = session.get(TestRunModel, UUID(body["id"]))

        assert run is not None
        assert run.status == TestRunStatusEnum.COMPLETED
        assert run.total_tests == 1
        assert run.passed_tests == 1
        assert run.failed_tests == 0

        assert len(run.test_cases) == 1
        assert len(run.test_cases[0].results) == 1
        assert len(run.agent_activities) == 5

        assert run.test_cases[0].endpoint == "/health"
        assert run.test_cases[0].results[0].actual_status_code == 200


def test_run_history_returns_persisted_run(database, monkeypatch):
    state = make_workflow_state()

    async def fake_workflow(raw_openapi_json, target_url):
        return state

    monkeypatch.setattr(
        runs_module,
        "run_test_workflow",
        fake_workflow,
    )

    created = asyncio.run(
        send_request(
            "POST",
            "/api/runs",
            json={
                "raw_openapi_json": '{"openapi":"3.0.0"}',
                "target_url": "https://api.example.com",
            },
        )
    )

    run_id = created.json()["id"]

    response = asyncio.run(send_request("GET", "/api/runs"))

    assert response.status_code == 200

    history = response.json()

    assert len(history) == 1
    assert history[0]["id"] == run_id
    assert history[0]["api_name"] == "Demo API"
    assert history[0]["status"] == "COMPLETED"
    assert history[0]["total_tests"] == 1
    assert history[0]["passed_tests"] == 1
    assert history[0]["failed_tests"] == 0
    assert history[0]["error_tests"] == 0


def test_run_detail_returns_cases_results_and_activities(
    database,
    monkeypatch,
):
    state = make_workflow_state()

    async def fake_workflow(raw_openapi_json, target_url):
        return state

    monkeypatch.setattr(
        runs_module,
        "run_test_workflow",
        fake_workflow,
    )

    created = asyncio.run(
        send_request(
            "POST",
            "/api/runs",
            json={
                "raw_openapi_json": '{"openapi":"3.0.0"}',
                "target_url": "https://api.example.com",
            },
        )
    )

    run_id = created.json()["id"]

    response = asyncio.run(send_request("GET", f"/api/runs/{run_id}"))

    assert response.status_code == 200

    detail = response.json()

    assert detail["id"] == run_id
    assert detail["status"] == "COMPLETED"
    assert len(detail["test_cases"]) == 1
    assert len(detail["test_cases"][0]["results"]) == 1
    assert detail["test_cases"][0]["results"][0]["status"] == "PASSED"
    assert len(detail["agent_activities"]) == 5


def test_run_report_returns_saved_qa_report(database, monkeypatch):
    state = make_workflow_state()

    async def fake_workflow(raw_openapi_json, target_url):
        return state

    monkeypatch.setattr(
        runs_module,
        "run_test_workflow",
        fake_workflow,
    )

    created = asyncio.run(
        send_request(
            "POST",
            "/api/runs",
            json={
                "raw_openapi_json": '{"openapi":"3.0.0"}',
                "target_url": "https://api.example.com",
            },
        )
    )

    run_id = created.json()["id"]

    response = asyncio.run(send_request("GET", f"/api/runs/{run_id}/report"))

    assert response.status_code == 200

    report = response.json()

    assert report["api_name"] == "Demo API"
    assert report["total_tests"] == 1
    assert report["passed_tests"] == 1
    assert report["failed_tests"] == 0


def test_failed_workflow_does_not_expose_internal_error(
    database,
    monkeypatch,
):
    sensitive_error = (
        "Database connection failed at "
        "postgres://internal.example.com "
        "password=secret-value"
    )

    async def failing_workflow(raw_openapi_json, target_url):
        raise RuntimeError(sensitive_error)

    monkeypatch.setattr(
        runs_module,
        "run_test_workflow",
        failing_workflow,
    )

    response = asyncio.run(
        send_request(
            "POST",
            "/api/runs",
            json={
                "raw_openapi_json": '{"openapi":"3.0.3"}',
                "target_url": "https://api.example.com",
            },
        )
    )

    assert response.status_code == 200

    body = response.json()

    assert body["status"] == "FAILED"
    assert body["error"] == (
        "The testing workflow failed. " "Check server logs for details."
    )
    assert "internal.example.com" not in response.text
    assert "secret-value" not in response.text

    with Session(database) as session:
        run = session.get(TestRunModel, UUID(body["id"]))

        assert run.status == TestRunStatusEnum.FAILED
        assert run.completed_at is not None
        assert run.report is None
        assert run.error == (
            "The testing workflow failed. " "Check server logs for details."
        )
        assert len(run.test_cases) == 0


def test_missing_run_returns_404(database):
    missing_id = uuid4()

    response = asyncio.run(
        send_request(
            "GET",
            f"/api/runs/{missing_id}",
        )
    )

    assert response.status_code == 404


def test_invalid_run_id_returns_422(database):
    response = asyncio.run(
        send_request(
            "GET",
            "/api/runs/not-a-valid-uuid",
        )
    )

    assert response.status_code == 422


def test_persistence_rejects_inconsistent_report_counters():
    state = make_workflow_state()

    state["final_report"].total_tests = 2

    with pytest.raises(
        ValueError,
        match="final report counters",
    ):
        persistence_module.persist_completed_run(
            uuid4(),
            state,
        )


def test_database_rejects_second_active_run(database):
    first_run_id = persistence_module.create_pending_run("https://api.example.com")

    with pytest.raises(
        persistence_module.ActiveRunExistsError,
        match="already active",
    ):
        persistence_module.create_pending_run("https://another-api.example.com")

    with Session(database) as session:
        first_run = session.get(TestRunModel, first_run_id)

        assert first_run is not None
        assert first_run.status == TestRunStatusEnum.RUNNING

        active_runs = (
            session.query(TestRunModel)
            .filter(
                TestRunModel.status.in_(
                    [
                        TestRunStatusEnum.PENDING,
                        TestRunStatusEnum.RUNNING,
                    ]
                )
            )
            .count()
        )

        assert active_runs == 1


@pytest.mark.parametrize(
    "finished_status",
    [
        TestRunStatusEnum.COMPLETED,
        TestRunStatusEnum.FAILED,
    ],
)
def test_new_run_allowed_after_previous_run_finishes(
    database,
    finished_status,
):
    first_run_id = persistence_module.create_pending_run("https://api.example.com")

    with Session(database) as session:
        first_run = session.get(TestRunModel, first_run_id)
        first_run.status = finished_status
        session.commit()

    second_run_id = persistence_module.create_pending_run(
        "https://another-api.example.com"
    )

    assert second_run_id != first_run_id

    with Session(database) as session:
        second_run = session.get(TestRunModel, second_run_id)

        assert second_run is not None
        assert second_run.status == TestRunStatusEnum.RUNNING


def test_create_run_returns_409_when_another_run_is_active(
    database,
    monkeypatch,
):
    second_request_response = None

    async def fake_workflow(raw_openapi_json, target_url):
        nonlocal second_request_response

        second_request_response = await send_request(
            "POST",
            "/api/runs",
            json={
                "raw_openapi_json": '{"openapi":"3.0.0"}',
                "target_url": "https://another-api.example.com",
            },
        )

        return make_workflow_state()

    monkeypatch.setattr(
        runs_module,
        "run_test_workflow",
        fake_workflow,
    )

    first_response = asyncio.run(
        send_request(
            "POST",
            "/api/runs",
            json={
                "raw_openapi_json": '{"openapi":"3.0.0"}',
                "target_url": "https://api.example.com",
            },
        )
    )

    assert first_response.status_code == 200
    assert first_response.json()["status"] == "COMPLETED"

    assert second_request_response is not None
    assert second_request_response.status_code == 409
    assert "already active" in second_request_response.json()["detail"]
