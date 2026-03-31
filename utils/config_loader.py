"""
Config loader — reads test suites from JSON or YAML files
and returns validated TestCase objects.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

try:
    import yaml
    _YAML_AVAILABLE = True
except ImportError:
    _YAML_AVAILABLE = False

from agent.models import TestCase
from utils.logger import get_logger

logger = get_logger(__name__)


def _read_raw(filepath: Path) -> list[dict[str, Any]]:
    suffix = filepath.suffix.lower()
    with filepath.open("r", encoding="utf-8") as fh:
        if suffix in {".yaml", ".yml"}:
            if not _YAML_AVAILABLE:
                raise RuntimeError("PyYAML not installed. Run: pip install pyyaml")
            data = yaml.safe_load(fh)
        elif suffix == ".json":
            data = json.load(fh)
        else:
            raise ValueError(f"Unsupported format '{suffix}'. Use .json or .yaml")

    if isinstance(data, list):
        return data
    if isinstance(data, dict) and "tests" in data:
        return data["tests"]
    raise ValueError("Test file must be a JSON array or a dict with a 'tests' key.")


def load_test_cases(filepath: str | Path) -> list[TestCase]:
    """Parse a test definition file and return a list of TestCase objects."""
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"Test file not found: {path}")

    logger.info(f"Loading test cases from '{path}'")
    raw_cases = _read_raw(path)

    test_cases: list[TestCase] = []
    for i, raw in enumerate(raw_cases):
        try:
            tc = TestCase.from_dict(raw)
            test_cases.append(tc)
        except Exception as exc:
            logger.warning(f"Skipping test case #{i + 1} — {exc}")

    logger.info(f"Loaded {len(test_cases)} valid test case(s).")
    return test_cases
