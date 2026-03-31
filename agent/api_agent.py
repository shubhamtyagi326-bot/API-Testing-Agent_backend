"""
APITestingAgent — top-level orchestrator that wires together
config loading → test execution → validation → reporting.
"""

from __future__ import annotations
from pathlib import Path

from agent.models import TestCase, TestResult
from agent.test_executor import execute_tests
from agent.report_generator import print_summary, save_json_report, save_html_report
from utils.config_loader import load_test_cases
from utils.logger import get_logger

logger = get_logger(__name__)


class APITestingAgent:
    """
    High-level agent that coordinates the full test lifecycle.

    Usage:
        agent = APITestingAgent(testfile="tests/sample_tests.json")
        results = agent.run()
    """

    def __init__(
        self,
        testfile: str | Path,
        max_concurrency: int = 5,
        json_report: str = "reports/report.json",
        html_report: str = "reports/report.html",
    ) -> None:
        self.testfile        = Path(testfile)
        self.max_concurrency = max_concurrency
        self.json_report     = json_report
        self.html_report     = html_report
        self._results: list[TestResult] = []

    def run(self) -> list[TestResult]:
        """Load tests, run them, generate reports; return results."""
        logger.info("═" * 60)
        logger.info("  API Testing Agent — starting")
        logger.info("═" * 60)

        # 1. Load
        test_cases: list[TestCase] = load_test_cases(self.testfile)
        if not test_cases:
            logger.warning("No test cases found. Exiting.")
            return []

        # 2. Execute (parallel threads)
        logger.info(f"\nRunning {len(test_cases)} test(s) "
                    f"(concurrency={self.max_concurrency})…\n")
        self._results = execute_tests(test_cases, max_concurrency=self.max_concurrency)

        # 3. Console summary
        print_summary(self._results)

        # 4. Persist reports
        save_json_report(self._results, self.json_report)
        save_html_report(self._results, self.html_report)

        logger.info("Done.\n")
        return self._results

    @property
    def results(self) -> list[TestResult]:
        return self._results
