
from typing import TypedDict

from app.schemas.agents import (
    AnalysisReport,
    ExecutedTestSuite,
    GeneratedTestSuite,
    PlannerPlan,
    QAReport,
)
from app.schemas.openapi import ParsedOpenAPISpec
from app.security.target_validator import ValidatedTarget


class TestWorkflowState(TypedDict, total=False):
    """Data passed between TestSmith workflow nodes."""

    raw_openapi_json: str
    target_url: str

    spec: ParsedOpenAPISpec
    target: ValidatedTarget

    plan: PlannerPlan
    suite: GeneratedTestSuite
    execution: ExecutedTestSuite

    analysis: AnalysisReport
    additional_plan: PlannerPlan
    additional_suite: GeneratedTestSuite
    additional_execution: ExecutedTestSuite

    final_report: QAReport
