"""
Test executor — sends HTTP requests in parallel (ThreadPoolExecutor + requests).
Supports httpx/asyncio when available; falls back to requests + threads.
"""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests as _requests
from requests import Session

from agent.models import TestCase, TestResult, TestStatus
from agent.response_validator import validate_response_requests
from utils.logger import get_logger

logger = get_logger(__name__)
_DEFAULT_TIMEOUT = 30.0


class _ResponseAdapter:
    """Thin adapter so the validator stays decoupled from the HTTP library."""
    def __init__(self, resp, elapsed_ms: float) -> None:
        self._resp = resp
        self.status_code: int = resp.status_code
        self.elapsed_ms: float = elapsed_ms
        self.content: bytes = resp.content

    def json(self):
        return self._resp.json()


def _execute_single(test_case: TestCase, session: Session) -> TestResult:
    """Execute one test case using the shared requests Session."""
    logger.info(f"  ▶  [{test_case.method}] {test_case.name}")

    try:
        start = time.perf_counter()
        resp = session.request(
            method=test_case.method,
            url=test_case.url,
            headers=test_case.headers or {},
            params=test_case.params or {},
            json=test_case.body,
            timeout=_DEFAULT_TIMEOUT,
            allow_redirects=True,
        )
        elapsed_ms = (time.perf_counter() - start) * 1000

    except _requests.Timeout:
        logger.error(f"  ✗  [{test_case.name}] Timeout")
        return TestResult(
            test_name=test_case.name, status=TestStatus.ERROR,
            error=f"Request timed out after {_DEFAULT_TIMEOUT}s",
            url=test_case.url, method=test_case.method, tags=test_case.tags,
        )
    except _requests.RequestException as exc:
        logger.error(f"  ✗  [{test_case.name}] Network error: {exc}")
        return TestResult(
            test_name=test_case.name, status=TestStatus.ERROR,
            error=str(exc), url=test_case.url, method=test_case.method, tags=test_case.tags,
        )

    adapter = _ResponseAdapter(resp, elapsed_ms)
    failures = validate_response_requests(test_case, adapter, elapsed_ms)
    status = TestStatus.PASSED if not failures else TestStatus.FAILED

    sym   = "✓" if status == TestStatus.PASSED else "✗"
    clr   = "\033[92m" if status == TestStatus.PASSED else "\033[91m"
    logger.info(f"  {sym}  {test_case.name} — {clr}{status}\033[0m ({resp.status_code}, {elapsed_ms:.0f} ms)")

    return TestResult(
        test_name=test_case.name, status=status,
        http_status=resp.status_code, response_time_ms=round(elapsed_ms, 2),
        failures=failures, url=test_case.url, method=test_case.method, tags=test_case.tags,
    )


def execute_tests(test_cases: list[TestCase], max_concurrency: int = 5) -> list[TestResult]:
    """Execute all test cases in parallel; return results in original order."""
    indexed: list[tuple[int, TestCase]] = []
    results_map: dict[int, TestResult] = {}

    for i, tc in enumerate(test_cases):
        if tc.skip:
            logger.info(f"  –  [{tc.name}] SKIPPED")
            results_map[i] = TestResult(
                test_name=tc.name, status=TestStatus.ERROR,
                error="Test marked as skip=true",
                url=tc.url, method=tc.method, tags=tc.tags,
            )
        else:
            indexed.append((i, tc))

    session = Session()
    with ThreadPoolExecutor(max_workers=max_concurrency) as pool:
        futures = {pool.submit(_execute_single, tc, session): i for i, tc in indexed}
        for future in as_completed(futures):
            idx = futures[future]
            try:
                results_map[idx] = future.result()
            except Exception as exc:
                tc = test_cases[idx]
                results_map[idx] = TestResult(
                    test_name=tc.name, status=TestStatus.ERROR,
                    error=str(exc), url=tc.url, method=tc.method, tags=tc.tags,
                )
    session.close()
    return [results_map[i] for i in range(len(test_cases))]
