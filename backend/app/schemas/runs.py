
from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.agents import QAReport


class RunCreateRequest(BaseModel):
    raw_openapi_json: str = Field(min_length=2)
    target_url: str = Field(min_length=8)


class RunCreateResponse(BaseModel):
    id: UUID
    api_name: str
    status: str
    created_at: datetime
    completed_at: datetime | None = None
    error: str | None = None


class RunHistoryItem(BaseModel):
    id: UUID
    api_name: str
    base_url: str
    status: str
    total_tests: int
    passed_tests: int
    failed_tests: int
    error_tests: int = 0
    skipped_tests: int = 0
    created_at: datetime
    completed_at: datetime | None = None


class TestResultResponse(BaseModel):
    id: UUID
    status: str
    actual_status_code: int | None = None
    response_time_ms: float | None = None
    response_body: str | None = None
    response_json: dict | list | None = None
    response_headers: dict[str, str] | None = None
    assertion_results: list[dict[str, Any]]
    error_message: str | None = None
    executed_at: datetime


class TestCaseResponse(BaseModel):
    id: UUID
    endpoint: str
    method: str
    scenario: str
    category: str
    status: str
    query_parameters: dict[str, Any]
    expected_status: int | None = None
    assertions: list[dict[str, Any]]
    results: list[TestResultResponse]


class AgentActivityResponse(BaseModel):
    id: UUID
    agent_name: str
    activity_message: str
    status: str
    created_at: datetime


class RunDetailResponse(BaseModel):
    id: UUID
    api_name: str
    base_url: str
    status: str
    total_tests: int
    passed_tests: int
    failed_tests: int
    error: str | None = None
    created_at: datetime
    completed_at: datetime | None = None
    test_cases: list[TestCaseResponse]
    agent_activities: list[AgentActivityResponse]


class RunReportResponse(QAReport):
    pass
