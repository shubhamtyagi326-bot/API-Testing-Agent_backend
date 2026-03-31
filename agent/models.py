"""
Shared data models for the API Testing Agent.
Uses dataclasses + stdlib only — no Pydantic required.

  TestCase       — defines a single API test (input)
  ValidationFailure — one failed assertion
  TestResult     — full outcome of running one TestCase (output)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


# ── Enums ─────────────────────────────────────────────────────────────────────

class HttpMethod(str, Enum):
    GET     = "GET"
    POST    = "POST"
    PUT     = "PUT"
    PATCH   = "PATCH"
    DELETE  = "DELETE"
    HEAD    = "HEAD"
    OPTIONS = "OPTIONS"


class TestStatus(str, Enum):
    PASSED = "PASSED"
    FAILED = "FAILED"
    ERROR  = "ERROR"   # network / unexpected error, not a logical failure


# ── Input model ───────────────────────────────────────────────────────────────

@dataclass
class TestCase:
    """Defines a single REST API test case as loaded from JSON/YAML."""

    name: str
    url:  str

    method:          str  = "GET"
    headers:         dict[str, str]           = field(default_factory=dict)
    params:          dict[str, Any]           = field(default_factory=dict)
    body:            dict[str, Any] | list | None = None

    # Validation expectations
    expected_status: int   = 200
    response_time_ms: float = 5000.0
    required_fields: list[str]              = field(default_factory=list)
    expected_body:   dict[str, Any] | None  = None

    # Metadata
    tags: list[str] = field(default_factory=list)
    skip: bool      = False

    # Allow unknown keys (e.g. "_comment") without crashing
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TestCase":
        known = {
            "name", "url", "method", "headers", "params", "body",
            "expected_status", "response_time_ms", "required_fields",
            "expected_body", "tags", "skip",
        }
        filtered = {k: v for k, v in data.items() if k in known}

        # Normalise method to uppercase string
        if "method" in filtered:
            filtered["method"] = str(filtered["method"]).upper()

        # Basic validation
        if not filtered.get("name"):
            raise ValueError("TestCase is missing required field 'name'")
        if not filtered.get("url"):
            raise ValueError("TestCase is missing required field 'url'")
        url = filtered["url"]
        if not url.startswith(("http://", "https://")):
            raise ValueError(f"URL must start with http:// or https://, got: {url!r}")

        return cls(**filtered)

    # Pydantic-style alias used by config_loader
    @classmethod
    def model_validate(cls, data: dict[str, Any]) -> "TestCase":
        return cls.from_dict(data)


# ── Output models ─────────────────────────────────────────────────────────────

@dataclass
class ValidationFailure:
    """One failed assertion check."""
    check:    str
    expected: Any
    actual:   Any
    message:  str


@dataclass
class TestResult:
    """Full result of executing one TestCase."""
    test_name:        str
    status:           TestStatus

    http_status:      int | None   = None
    response_time_ms: float | None = None
    failures:         list[ValidationFailure] = field(default_factory=list)
    error:            str | None   = None
    url:              str          = ""
    method:           str          = ""
    tags:             list[str]    = field(default_factory=list)
