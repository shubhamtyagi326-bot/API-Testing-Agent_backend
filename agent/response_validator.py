"""
Response validator — runs all assertion checks against a raw HTTP response
and returns a list of ValidationFailure objects.
Works with both httpx.Response and the _ResponseAdapter wrapper around requests.Response.
"""

from __future__ import annotations
from typing import Any

from agent.models import TestCase, ValidationFailure
from utils.logger import get_logger

logger = get_logger(__name__)


def _check_status_code(expected: int, actual: int) -> ValidationFailure | None:
    if actual != expected:
        return ValidationFailure(
            check="status_code", expected=expected, actual=actual,
            message=f"Expected status {expected}, got {actual}",
        )
    return None


def _check_response_time(max_ms: float, actual_ms: float) -> ValidationFailure | None:
    if actual_ms > max_ms:
        return ValidationFailure(
            check="response_time",
            expected=f"<= {max_ms} ms", actual=f"{actual_ms:.1f} ms",
            message=f"Response took {actual_ms:.1f} ms (limit: {max_ms} ms)",
        )
    return None


def _check_required_fields(required: list[str], body: Any) -> list[ValidationFailure]:
    failures: list[ValidationFailure] = []
    if not isinstance(body, (dict, list)):
        if required:
            failures.append(ValidationFailure(
                check="required_fields", expected=required,
                actual=type(body).__name__,
                message="Response body is not a JSON object or array; cannot check fields",
            ))
        return failures

    sample = body[0] if isinstance(body, list) and body else body
    for field in required:
        if not isinstance(sample, dict) or field not in sample:
            failures.append(ValidationFailure(
                check="required_field", expected=field,
                actual=list(sample.keys()) if isinstance(sample, dict) else sample,
                message=f"Required field '{field}' is missing from the response",
            ))
    return failures


def _check_expected_body(expected: dict[str, Any], body: Any) -> list[ValidationFailure]:
    failures: list[ValidationFailure] = []
    if not isinstance(body, dict):
        failures.append(ValidationFailure(
            check="expected_body", expected=expected, actual=body,
            message="Cannot assert expected_body values — response is not a JSON object",
        ))
        return failures

    for key, exp_val in expected.items():
        actual_val = body.get(key, "__MISSING__")
        if actual_val == "__MISSING__":
            failures.append(ValidationFailure(
                check="expected_body_field_missing",
                expected={key: exp_val}, actual="<key not present>",
                message=f"Expected key '{key}' not found in response body",
            ))
        elif actual_val != exp_val:
            failures.append(ValidationFailure(
                check="expected_body_value",
                expected={key: exp_val}, actual={key: actual_val},
                message=f"Field '{key}': expected {exp_val!r}, got {actual_val!r}",
            ))
    return failures


def validate_response_requests(test_case: TestCase, response, elapsed_ms: float) -> list[ValidationFailure]:
    """
    Run all validation checks against a response adapter.

    Args:
        test_case:   The original test definition.
        response:    Object with .status_code, .content, .json() method.
        elapsed_ms:  Measured response time in milliseconds.

    Returns:
        A (possibly empty) list of ValidationFailure objects.
    """
    failures: list[ValidationFailure] = []

    # 1. Status code
    if (f := _check_status_code(test_case.expected_status, response.status_code)):
        failures.append(f)
        logger.debug(f"[{test_case.name}] ✗ Status: {f.message}")

    # 2. Response time
    if (f := _check_response_time(test_case.response_time_ms, elapsed_ms)):
        failures.append(f)
        logger.debug(f"[{test_case.name}] ✗ Time: {f.message}")

    # 3. Parse JSON body (best-effort)
    body: Any = None
    if response.content:
        try:
            body = response.json()
        except Exception:
            logger.debug(f"[{test_case.name}] Response body is not valid JSON.")

    # 4. Required fields
    if test_case.required_fields:
        for f in _check_required_fields(test_case.required_fields, body):
            failures.append(f)
            logger.debug(f"[{test_case.name}] ✗ Field: {f.message}")

    # 5. Expected body key-value pairs
    if test_case.expected_body and body is not None:
        for f in _check_expected_body(test_case.expected_body, body):
            failures.append(f)
            logger.debug(f"[{test_case.name}] ✗ Body: {f.message}")

    return failures


# Alias for backward compatibility if anything imports the old name
validate_response = validate_response_requests
