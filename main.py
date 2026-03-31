#!/usr/bin/env python3
"""
main.py — CLI entry point for the API Testing Agent.

Usage examples:
    python main.py
    python main.py --testfile tests/sample_tests.json
    python main.py --testfile tests/sample_tests.json --concurrency 10
    python main.py --testfile tests/sample_tests.json --json-out reports/my_report.json
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Ensure project root is on sys.path when running as a script
sys.path.insert(0, str(Path(__file__).parent))

from agent.api_agent import APITestingAgent
from agent.models import TestStatus
from utils.logger import get_logger

logger = get_logger(__name__)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="api-testing-agent",
        description="🤖 AI-powered REST API Testing Agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py
  python main.py --testfile tests/sample_tests.json
  python main.py --testfile tests/sample_tests.json --concurrency 10
  python main.py --testfile tests/sample_tests.json --json-out reports/ci_report.json
        """,
    )

    parser.add_argument(
        "--testfile", "-t",
        type=str,
        default="tests/sample_tests.json",
        help="Path to the JSON or YAML test definition file (default: tests/sample_tests.json)",
    )
    parser.add_argument(
        "--concurrency", "-c",
        type=int,
        default=5,
        help="Maximum number of parallel HTTP requests (default: 5)",
    )
    parser.add_argument(
        "--json-out",
        type=str,
        default="reports/report.json",
        help="Output path for the JSON report (default: reports/report.json)",
    )
    parser.add_argument(
        "--html-out",
        type=str,
        default="reports/report.html",
        help="Output path for the HTML report (default: reports/report.html)",
    )
    parser.add_argument(
        "--fail-fast",
        action="store_true",
        help="Exit with code 1 if any test fails or errors",
    )

    return parser.parse_args()


def main() -> None:
    args = parse_args()

    agent = APITestingAgent(
        testfile=args.testfile,
        max_concurrency=args.concurrency,
        json_report=args.json_out,
        html_report=args.html_out,
    )

    results = agent.run()

    # Determine exit code
    any_failure = any(
        r.status in {TestStatus.FAILED, TestStatus.ERROR} for r in results
    )

    if args.fail_fast and any_failure:
        logger.warning("--fail-fast: exiting with code 1 due to test failures.")
        sys.exit(1)


if __name__ == "__main__":
    main()
