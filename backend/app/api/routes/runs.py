import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_engine
from app.models import TestCase, TestRun
from app.models.enums import TestRunStatus
from app.schemas.runs import (
    RunCreateRequest,
    RunCreateResponse,
    RunDetailResponse,
    RunHistoryItem,
    RunReportResponse,
)
from app.services.run_persistence import (
    ActiveRunExistsError,
    create_pending_run,
    mark_run_failed,
    persist_completed_run,
)
from app.workflows.graph import run_test_workflow
from app.security.auth import require_authenticated_user

router = APIRouter(
    prefix="/runs",
    tags=["Test Runs"],
    dependencies=[Depends(require_authenticated_user)],
)
logger = logging.getLogger(__name__)


def _enum_value(value) -> str:
    return value.value if hasattr(value, "value") else str(value)


def _safe_public_error(error: str | None) -> str | None:
    """Never expose persisted internal exception details."""

    if error:
        return "The testing workflow failed. " "Check server logs for details."

    return None


def _history_item(run: TestRun) -> RunHistoryItem:
    report = run.report or {}

    return RunHistoryItem(
        id=run.id,
        api_name=run.api_name,
        base_url=run.base_url,
        status=_enum_value(run.status),
        total_tests=run.total_tests,
        passed_tests=run.passed_tests,
        failed_tests=run.failed_tests,
        error_tests=report.get("error_tests", 0),
        skipped_tests=report.get("skipped_tests", 0),
        created_at=run.created_at,
        completed_at=run.completed_at,
    )


@router.post("", response_model=RunCreateResponse)
async def create_run(
    request: RunCreateRequest,
) -> RunCreateResponse:
    """Execute an API testing workflow and persist its final report."""

    try:
        run_id = create_pending_run(request.target_url)

    except ActiveRunExistsError as exc:
        raise HTTPException(
            status_code=409,
            detail="Another test run is already active. Please try again after it finishes.",
        ) from exc

    except Exception as exc:
        logger.exception("Could not create a test run.")
        raise HTTPException(
            status_code=503,
            detail="Could not create a test run in the database.",
        ) from exc

    try:
        state = await run_test_workflow(
            raw_openapi_json=request.raw_openapi_json,
            target_url=request.target_url,
        )

        persist_completed_run(run_id, state)

    except Exception as exc:
        logger.exception(
            "Test workflow failed for run %s.",
            run_id,
        )

        try:
            mark_run_failed(run_id)
        except Exception:
            logger.exception(
                "Could not mark test run %s as failed.",
                run_id,
            )
            raise HTTPException(
                status_code=503,
                detail="The test run failed and its status could not be saved.",
            ) from exc

    with Session(get_engine()) as session:
        run = session.get(TestRun, run_id)

        if run is None:
            raise HTTPException(
                status_code=500,
                detail="The test run could not be retrieved.",
            )

        return RunCreateResponse(
            id=run.id,
            api_name=run.api_name,
            status=_enum_value(run.status),
            created_at=run.created_at,
            completed_at=run.completed_at,
            error=_safe_public_error(run.error),
        )


@router.get("", response_model=list[RunHistoryItem])
def list_runs(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[RunHistoryItem]:
    """Return recent test runs, newest first."""

    with Session(get_engine()) as session:
        statement = (
            select(TestRun)
            .order_by(TestRun.created_at.desc())
            .offset(offset)
            .limit(limit)
        )

        runs = session.scalars(statement).all()

        return [_history_item(run) for run in runs]


@router.get("/{run_id}", response_model=RunDetailResponse)
def get_run(run_id: UUID) -> RunDetailResponse:
    """Return a test run and its persisted execution evidence."""

    with Session(get_engine()) as session:
        statement = (
            select(TestRun)
            .where(TestRun.id == run_id)
            .options(
                selectinload(TestRun.test_cases).selectinload(TestCase.results),
                selectinload(TestRun.agent_activities),
            )
        )

        run = session.scalar(statement)

        if run is None:
            raise HTTPException(
                status_code=404,
                detail="Test run not found.",
            )

        return RunDetailResponse(
            id=run.id,
            api_name=run.api_name,
            base_url=run.base_url,
            status=_enum_value(run.status),
            total_tests=run.total_tests,
            passed_tests=run.passed_tests,
            failed_tests=run.failed_tests,
            error=_safe_public_error(run.error),
            created_at=run.created_at,
            completed_at=run.completed_at,
            test_cases=[
                {
                    "id": case.id,
                    "endpoint": case.endpoint,
                    "method": case.method,
                    "scenario": case.scenario,
                    "category": case.category,
                    "status": _enum_value(case.status),
                    "query_parameters": case.query_parameters,
                    "expected_status": case.expected_status,
                    "assertions": case.assertions,
                    "results": [
                        {
                            "id": result.id,
                            "status": _enum_value(result.status),
                            "actual_status_code": result.actual_status_code,
                            "response_time_ms": result.response_time_ms,
                            "response_body": result.response_body,
                            "response_json": result.response_json,
                            "response_headers": result.response_headers,
                            "assertion_results": result.assertion_results,
                            "error_message": (
                                "The API request could not be completed."
                                if result.error_message
                                else None
                            ),
                            "executed_at": result.executed_at,
                        }
                        for result in case.results
                    ],
                }
                for case in run.test_cases
            ],
            agent_activities=[
                {
                    "id": activity.id,
                    "agent_name": activity.agent_name,
                    "activity_message": activity.activity_message,
                    "status": _enum_value(activity.status),
                    "created_at": activity.created_at,
                }
                for activity in run.agent_activities
            ],
        )


@router.get("/{run_id}/report", response_model=RunReportResponse)
def get_run_report(run_id: UUID) -> RunReportResponse:
    """Return the final QA report for a completed run."""

    with Session(get_engine()) as session:
        run = session.get(TestRun, run_id)

        if run is None:
            raise HTTPException(
                status_code=404,
                detail="Test run not found.",
            )

        if run.status != TestRunStatus.COMPLETED or not run.report:
            raise HTTPException(
                status_code=409,
                detail="A completed QA report is not available for this run.",
            )

        return RunReportResponse.model_validate(run.report)
