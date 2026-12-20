import asyncio

import pytest

from app.agents.executor import (
    ExecutorService,
    ExecutorValidationError,
    evaluate_assertion,
)
from app.schemas.agents import (
    GeneratedTestCase,
    GeneratedTestSuite,
    GeneratorAssertion,
)
from app.schemas.openapi import ParsedOpenAPISpec
from app.security.target_validator import ValidatedTarget
from app.services.http_executor import (
    ExecutionResponse,
    HttpExecutionError,
)


def make_case(assertions=None, expected_status=200):
    return GeneratedTestCase(
        endpoint="/health",
        method="GET",
        scenario="Check API health",
        category="HAPPY_PATH",
        query_parameters={},
        expected_status=expected_status,
        assertions=assertions or [],
    )


def make_suite(cases=None):
    return GeneratedTestSuite(
        api_name="Demo API",
        api_version="1.0.0",
        test_cases=cases or [make_case()],
    )


def make_target():
    return ValidatedTarget(
        url="https://api.example.com",
        hostname="api.example.com",
        port=443,
        resolved_addresses=("93.184.216.34",),
    )


def make_spec():
    return ParsedOpenAPISpec(
        title="Demo API",
        version="1.0.0",
        openapi_version="3.0.3",
        servers=[{"url": "https://api.example.com"}],
        operations=[],
    )


def make_response(
    status_code=200,
    body=b'{"status":"ok","count":3,"active":true}',
):
    return ExecutionResponse(
        method="GET",
        url="https://api.example.com/health",
        status_code=status_code,
        headers={"content-type": "application/json"},
        body=body,
        response_time_ms=12.5,
    )


class FakeHttpExecutor:
    def __init__(self, responses=None, error=None):
        self.responses = list(responses or [make_response()])
        self.error = error
        self.calls = 0

    async def execute(self, **kwargs):
        self.calls += 1

        if self.error:
            raise self.error

        return self.responses.pop(0)


def test_exists_assertion_passes():
    assertion = GeneratorAssertion(
        json_path="$.status",
        assertion_type="exists",
    )

    result = evaluate_assertion(
        {"status": "ok"},
        assertion,
    )

    assert result.passed is True


def test_exists_assertion_fails_for_missing_property():
    assertion = GeneratorAssertion(
        json_path="$.missing",
        assertion_type="exists",
    )

    result = evaluate_assertion(
        {"status": "ok"},
        assertion,
    )

    assert result.passed is False


def test_type_assertion_checks_json_type():
    assertion = GeneratorAssertion(
        json_path="$.count",
        assertion_type="type",
        expected_type="integer",
    )

    result = evaluate_assertion(
        {"count": 3},
        assertion,
    )

    assert result.passed is True


def test_boolean_does_not_pass_integer_assertion():
    assertion = GeneratorAssertion(
        json_path="$.active",
        assertion_type="type",
        expected_type="integer",
    )

    result = evaluate_assertion(
        {"active": True},
        assertion,
    )

    assert result.passed is False


def test_equals_assertion_passes():
    assertion = GeneratorAssertion(
        json_path="$.status",
        assertion_type="equals",
        expected_value="ok",
    )

    result = evaluate_assertion(
        {"status": "ok"},
        assertion,
    )

    assert result.passed is True


def test_equals_assertion_distinguishes_boolean_and_integer():
    assertion = GeneratorAssertion(
        json_path="$.value",
        assertion_type="equals",
        expected_value=1,
    )

    result = evaluate_assertion(
        {"value": True},
        assertion,
    )

    assert result.passed is False


def test_missing_json_path_fails_type_assertion():
    assertion = GeneratorAssertion(
        json_path="$.missing",
        assertion_type="type",
        expected_type="string",
    )

    result = evaluate_assertion(
        {"status": "ok"},
        assertion,
    )

    assert result.passed is False


def test_invalid_json_path_fails_safely():
    assertion = GeneratorAssertion(
        json_path="$[0]",
        assertion_type="exists",
    )

    result = evaluate_assertion(
        ["value"],
        assertion,
    )

    assert result.passed is False


def test_successful_execution_returns_passed():
    fake = FakeHttpExecutor()
    service = ExecutorService(http_executor=fake)

    result = asyncio.run(
        service.execute_test_case(
            test_case=make_case(
                [
                    GeneratorAssertion(
                        json_path="$.status",
                        assertion_type="equals",
                        expected_value="ok",
                    )
                ]
            ),
            target=make_target(),
            spec=make_spec(),
        )
    )

    assert result.status == "PASSED"
    assert result.actual_status_code == 200
    assert result.response_time_ms == 12.5
    assert result.assertion_results[0].passed is True


def test_status_mismatch_returns_failed():
    fake = FakeHttpExecutor(responses=[make_response(status_code=500)])
    service = ExecutorService(http_executor=fake)

    result = asyncio.run(
        service.execute_test_case(
            make_case(),
            make_target(),
            make_spec(),
        )
    )

    assert result.status == "FAILED"
    assert result.actual_status_code == 500


def test_assertion_failure_returns_failed():
    fake = FakeHttpExecutor()
    service = ExecutorService(http_executor=fake)

    result = asyncio.run(
        service.execute_test_case(
            make_case(
                [
                    GeneratorAssertion(
                        json_path="$.status",
                        assertion_type="equals",
                        expected_value="failed",
                    )
                ]
            ),
            make_target(),
            make_spec(),
        )
    )

    assert result.status == "FAILED"
    assert result.assertion_results[0].passed is False


def test_invalid_json_with_assertions_returns_failed():
    fake = FakeHttpExecutor(responses=[make_response(body=b"not-json")])
    service = ExecutorService(http_executor=fake)

    result = asyncio.run(
        service.execute_test_case(
            make_case(
                [
                    GeneratorAssertion(
                        json_path="$.status",
                        assertion_type="exists",
                    )
                ]
            ),
            make_target(),
            make_spec(),
        )
    )

    assert result.status == "FAILED"
    assert result.response_json is None
    assert result.assertion_results[0].passed is False


def test_http_execution_error_returns_safe_error():
    fake = FakeHttpExecutor(
        error=HttpExecutionError(
            "Connection failed: https://internal.example.com " "token=secret-value"
        )
    )
    service = ExecutorService(http_executor=fake)

    result = asyncio.run(
        service.execute_test_case(
            make_case(),
            make_target(),
            make_spec(),
        )
    )

    assert result.status == "ERROR"
    assert result.error_message == "The API request could not be completed."
    assert "internal.example.com" not in result.error_message
    assert "secret-value" not in result.error_message
    assert result.actual_status_code is None


def test_suite_aggregates_results():
    fake = FakeHttpExecutor(
        responses=[
            make_response(status_code=200),
            make_response(status_code=500),
        ]
    )
    service = ExecutorService(http_executor=fake)

    suite = make_suite(
        [
            make_case(),
            make_case(expected_status=200),
        ]
    )

    result = asyncio.run(
        service.execute_test_suite(
            suite=suite,
            target=make_target(),
            spec=make_spec(),
        )
    )

    assert result.total_tests == 2
    assert result.passed_tests == 1
    assert result.failed_tests == 1
    assert result.error_tests == 0
    assert fake.calls == 2


def test_suite_rejects_more_than_ten_cases():
    fake = FakeHttpExecutor()
    service = ExecutorService(http_executor=fake)

    suite = GeneratedTestSuite.model_construct(
        api_name="Demo API",
        api_version="1.0.0",
        test_cases=[make_case() for _ in range(11)],
    )

    with pytest.raises(ExecutorValidationError):
        asyncio.run(
            service.execute_test_suite(
                suite=suite,
                target=make_target(),
                spec=make_spec(),
            )
        )

    assert fake.calls == 0


def test_suite_executes_cases_sequentially():
    class SequentialFake:
        def __init__(self):
            self.active = 0
            self.max_active = 0

        async def execute(self, **kwargs):
            self.active += 1
            self.max_active = max(self.max_active, self.active)

            await asyncio.sleep(0)

            self.active -= 1
            return make_response()

    fake = SequentialFake()
    service = ExecutorService(http_executor=fake)

    asyncio.run(
        service.execute_test_suite(
            suite=make_suite(
                [
                    make_case(),
                    make_case(),
                    make_case(),
                ]
            ),
            target=make_target(),
            spec=make_spec(),
        )
    )

    assert fake.max_active == 1
