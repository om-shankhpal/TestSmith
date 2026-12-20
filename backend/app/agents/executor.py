import json
import math
import re
from typing import Any

from app.schemas.agents import (
    AssertionExecutionResult,
    ExecutedTestCaseResult,
    ExecutedTestSuite,
    GeneratedTestCase,
    GeneratedTestSuite,
)
from app.schemas.openapi import ParsedOpenAPISpec
from app.security.target_validator import ValidatedTarget
from app.services.http_executor import (
    HttpExecutionError,
    HttpExecutionService,
    HttpExecutionTimeoutError,
    InvalidOperationPathError,
    ResponseTooLargeError,
    ServerTargetMismatchError,
    UnsupportedMethodError,
)

JSON_PATH_PATTERN = re.compile(r"^\$(?:\.[A-Za-z_][A-Za-z0-9_]*)+$")

MAX_TEST_CASES = 10


class ExecutorValidationError(ValueError):
    """Raised when an execution suite exceeds platform restrictions."""


def _get_json_path_value(
    document: Any,
    json_path: str,
) -> tuple[bool, Any]:
    """Resolve a simple object-property JSON path."""

    if not JSON_PATH_PATTERN.fullmatch(json_path):
        return False, None

    current = document

    for property_name in json_path[2:].split("."):
        if not isinstance(current, dict) or property_name not in current:
            return False, None

        current = current[property_name]

    return True, current


def _json_type_matches(value: Any, expected_type: str) -> bool:
    """Compare JSON types without Python's bool-is-an-int ambiguity."""

    if expected_type == "null":
        return value is None

    if expected_type == "boolean":
        return isinstance(value, bool)

    if expected_type == "integer":
        return isinstance(value, int) and not isinstance(value, bool)

    if expected_type == "number":
        return (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value)
        )

    if expected_type == "string":
        return isinstance(value, str)

    if expected_type == "array":
        return isinstance(value, list)

    if expected_type == "object":
        return isinstance(value, dict)

    return False


def _json_values_equal(actual: Any, expected: Any) -> bool:
    """Compare JSON values while distinguishing booleans from numbers."""

    if isinstance(actual, bool) or isinstance(expected, bool):
        return type(actual) is type(expected) and actual == expected

    if isinstance(actual, (int, float)) and isinstance(expected, (int, float)):
        return (
            not isinstance(actual, bool)
            and not isinstance(expected, bool)
            and actual == expected
        )

    return type(actual) is type(expected) and actual == expected


def evaluate_assertion(
    document: Any,
    assertion: Any,
) -> AssertionExecutionResult:
    """Evaluate one Generator-approved assertion against parsed JSON."""

    found, actual = _get_json_path_value(
        document,
        assertion.json_path,
    )

    if assertion.assertion_type == "exists":
        passed = found

        return AssertionExecutionResult(
            json_path=assertion.json_path,
            assertion_type="exists",
            passed=passed,
            expected="property exists",
            actual=actual if found else None,
            message=(
                "Property exists in the response."
                if passed
                else "Expected property was not found in the response."
            ),
        )

    if not found:
        return AssertionExecutionResult(
            json_path=assertion.json_path,
            assertion_type=assertion.assertion_type,
            passed=False,
            expected=(
                assertion.expected_type
                if assertion.assertion_type == "type"
                else assertion.expected_value
            ),
            actual=None,
            message="Property was not found in the response.",
        )

    if assertion.assertion_type == "type":
        expected_type = assertion.expected_type
        passed = expected_type is not None and _json_type_matches(actual, expected_type)

        return AssertionExecutionResult(
            json_path=assertion.json_path,
            assertion_type="type",
            passed=passed,
            expected=expected_type,
            actual=actual,
            message=(
                "Response property has the expected JSON type."
                if passed
                else f"Expected JSON type {expected_type!r}."
            ),
        )

    if assertion.assertion_type == "equals":
        passed = _json_values_equal(
            actual,
            assertion.expected_value,
        )

        return AssertionExecutionResult(
            json_path=assertion.json_path,
            assertion_type="equals",
            passed=passed,
            expected=assertion.expected_value,
            actual=actual,
            message=(
                "Response property matches the expected value."
                if passed
                else "Response property does not match the expected value."
            ),
        )

    return AssertionExecutionResult(
        json_path=assertion.json_path,
        assertion_type=assertion.assertion_type,
        passed=False,
        expected=None,
        actual=actual,
        message="Unsupported assertion type.",
    )


def _parse_json_body(body: bytes) -> dict | list | None:
    """Parse a JSON object or array response body when possible."""

    if not body:
        return None

    try:
        parsed = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None

    if isinstance(parsed, (dict, list)):
        return parsed

    return None


def _safe_execution_error(exc: Exception) -> str:
    """Return a safe, user-facing execution error."""

    if isinstance(exc, HttpExecutionTimeoutError):
        return "The API request timed out."

    if isinstance(exc, ResponseTooLargeError):
        return "The API response exceeded the 1 MB limit."

    if isinstance(exc, UnsupportedMethodError):
        return "The requested HTTP method is not supported."

    if isinstance(exc, InvalidOperationPathError):
        return "The documented operation path is invalid or unsafe."

    if isinstance(exc, ServerTargetMismatchError):
        return "The target does not match the declared OpenAPI server."

    if isinstance(exc, HttpExecutionError):
        return "The API request could not be completed."

    return "The generated test operation was invalid."


class ExecutorService:
    """Execute generated tests using the secure deterministic HTTP engine."""

    def __init__(
        self,
        http_executor: HttpExecutionService | None = None,
    ) -> None:
        self.http_executor = http_executor or HttpExecutionService()

    async def execute_test_case(
        self,
        test_case: GeneratedTestCase,
        target: ValidatedTarget,
        spec: ParsedOpenAPISpec,
    ) -> ExecutedTestCaseResult:
        """Execute one generated test case and evaluate its assertions."""

        try:
            response = await self.http_executor.execute(
                target=target,
                spec=spec,
                method=test_case.method,
                path=test_case.endpoint,
                query_params=test_case.query_parameters,
            )

        except (HttpExecutionError, ValueError) as exc:
            return ExecutedTestCaseResult(
                endpoint=test_case.endpoint,
                method=test_case.method,
                scenario=test_case.scenario,
                category=test_case.category,
                status="ERROR",
                expected_status=test_case.expected_status,
                error_message=_safe_execution_error(exc),
            )

        response_body = response.body.decode(
            "utf-8",
            errors="replace",
        )
        response_json = _parse_json_body(response.body)

        assertion_results: list[AssertionExecutionResult] = []

        if test_case.assertions:
            if response_json is None:
                for assertion in test_case.assertions:
                    assertion_results.append(
                        AssertionExecutionResult(
                            json_path=assertion.json_path,
                            assertion_type=assertion.assertion_type,
                            passed=False,
                            expected=(
                                assertion.expected_type
                                if assertion.assertion_type == "type"
                                else assertion.expected_value
                            ),
                            actual=None,
                            message=(
                                "The response did not contain a valid "
                                "JSON object or array."
                            ),
                        )
                    )
            else:
                assertion_results = [
                    evaluate_assertion(response_json, assertion)
                    for assertion in test_case.assertions
                ]

        status_matches = response.status_code == test_case.expected_status
        assertions_passed = all(result.passed for result in assertion_results)

        final_status = "PASSED" if status_matches and assertions_passed else "FAILED"

        return ExecutedTestCaseResult(
            endpoint=test_case.endpoint,
            method=test_case.method,
            scenario=test_case.scenario,
            category=test_case.category,
            status=final_status,
            expected_status=test_case.expected_status,
            actual_status_code=response.status_code,
            response_time_ms=response.response_time_ms,
            response_body=response_body,
            response_json=response_json,
            response_headers=response.headers,
            assertion_results=assertion_results,
        )

    async def execute_test_suite(
        self,
        suite: GeneratedTestSuite,
        target: ValidatedTarget,
        spec: ParsedOpenAPISpec,
    ) -> ExecutedTestSuite:
        """Execute a suite sequentially, respecting the ten-test MVP limit."""

        if not suite.test_cases:
            raise ExecutorValidationError("The generated test suite cannot be empty.")

        if len(suite.test_cases) > MAX_TEST_CASES:
            raise ExecutorValidationError(
                f"A test suite cannot contain more than "
                f"{MAX_TEST_CASES} test cases."
            )

        results: list[ExecutedTestCaseResult] = []

        # Deliberately sequential: no parallel HTTP requests.
        for test_case in suite.test_cases:
            result = await self.execute_test_case(
                test_case=test_case,
                target=target,
                spec=spec,
            )
            results.append(result)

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
