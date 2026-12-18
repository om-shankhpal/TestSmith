
import pytest

from app.agents.model_retry import invoke_with_retry


class FakeModel:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = 0

    def invoke(self, prompt):
        self.calls += 1
        outcome = self.outcomes.pop(0)

        if isinstance(outcome, Exception):
            raise outcome

        return outcome


def test_retries_temporary_503_and_succeeds(monkeypatch):
    delays = []
    monkeypatch.setattr(
        "app.agents.model_retry.time.sleep",
        delays.append,
    )

    model = FakeModel([
        RuntimeError("503 UNAVAILABLE"),
        "success",
    ])

    result = invoke_with_retry(
        model,
        "test prompt",
        agent_name="Test",
    )

    assert result == "success"
    assert model.calls == 2
    assert delays == [1]


def test_retries_until_max_attempts(monkeypatch):
    delays = []
    monkeypatch.setattr(
        "app.agents.model_retry.time.sleep",
        delays.append,
    )

    model = FakeModel([
        RuntimeError("503 UNAVAILABLE"),
        RuntimeError("503 UNAVAILABLE"),
        RuntimeError("503 UNAVAILABLE"),
    ])

    with pytest.raises(RuntimeError, match="503 UNAVAILABLE"):
        invoke_with_retry(
            model,
            "test prompt",
            agent_name="Test",
        )

    assert model.calls == 3
    assert delays == [1, 2]


def test_does_not_retry_invalid_argument(monkeypatch):
    delays = []
    monkeypatch.setattr(
        "app.agents.model_retry.time.sleep",
        delays.append,
    )

    model = FakeModel([
        RuntimeError("400 INVALID_ARGUMENT"),
        "success",
    ])

    with pytest.raises(RuntimeError, match="400 INVALID_ARGUMENT"):
        invoke_with_retry(
            model,
            "test prompt",
            agent_name="Test",
        )

    assert model.calls == 1
    assert delays == []


def test_retries_rate_limit(monkeypatch):
    delays = []
    monkeypatch.setattr(
        "app.agents.model_retry.time.sleep",
        delays.append,
    )

    model = FakeModel([
        RuntimeError("429 RESOURCE_EXHAUSTED"),
        "success",
    ])

    result = invoke_with_retry(
        model,
        "test prompt",
        agent_name="Test",
    )

    assert result == "success"
    assert model.calls == 2
    assert delays == [1]
