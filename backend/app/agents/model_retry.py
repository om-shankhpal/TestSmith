
import logging
import re
import time
from typing import Any

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
RETRY_DELAYS_SECONDS = (1, 2)


def _is_retryable_error(error: Exception) -> bool:
    """Return True only for temporary provider errors."""

    # Check structured status attributes first.
    for attribute in ("status_code", "code"):
        value = getattr(error, attribute, None)

        if callable(value):
            try:
                value = value()
            except Exception:
                value = None

        if value is not None:
            value_text = str(value).upper()

            if value_text in {"429", "500", "502", "503", "504"}:
                return True

            if value_text in {
                "400", "401", "403", "404", "INVALID_ARGUMENT",
                "UNAUTHENTICATED", "PERMISSION_DENIED",
                "NOT_FOUND",
            }:
                return False

    message = str(error).upper()

    # Do not retry known permanent client/configuration errors.
    if re.search(r"\b(400|401|403|404)\b", message):
        return False

    if any(
        marker in message
        for marker in (
            "INVALID_ARGUMENT",
            "UNAUTHENTICATED",
            "PERMISSION_DENIED",
            "API KEY NOT VALID",
            "API_KEY_INVALID",
        )
    ):
        return False

    # Retry only known temporary HTTP/provider statuses.
    return bool(re.search(r"\b(429|500|502|503|504)\b", message))


def invoke_with_retry(
    model: Any,
    prompt: Any,
    *,
    agent_name: str,
) -> Any:
    """Invoke a model with bounded retries for temporary provider errors."""

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return model.invoke(prompt)

        except Exception as error:
            if attempt >= MAX_ATTEMPTS or not _is_retryable_error(error):
                logger.exception(
                    "%s Gemini request failed on attempt %s/%s.",
                    agent_name,
                    attempt,
                    MAX_ATTEMPTS,
                )
                raise

            delay = RETRY_DELAYS_SECONDS[attempt - 1]

            logger.warning(
                "%s Gemini request received a temporary error "
                "on attempt %s/%s. Retrying in %s second(s): %s",
                agent_name,
                attempt,
                MAX_ATTEMPTS,
                delay,
                error,
            )

            time.sleep(delay)

    raise RuntimeError(f"{agent_name} Gemini request failed unexpectedly.")
