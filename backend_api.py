"""
backend_api.py — FastAPI backend for APIForge.

Two modes:
  POST /fire       → single live request (like Postman) — returns raw response
  POST /run-tests  → run full test suite through the agent → returns report

Run:
    uvicorn backend_api:app --reload --port 8000
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

import requests as _req
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).parent))
from agent.api_agent import APITestingAgent

app = FastAPI(title="APIForge", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── models ────────────────────────────────────────────────────────────────────

class FireRequest(BaseModel):
    """Single live request — like clicking Send in Postman."""
    method: str = "GET"
    url: str
    headers: dict[str, str] = {}
    params: dict[str, str] = {}
    body: Any = None
    auth_type: str = "none"          # none | bearer | basic | api_key
    auth_token: str = ""             # Bearer token value
    auth_username: str = ""          # Basic auth username
    auth_password: str = ""          # Basic auth password
    auth_key_name: str = "X-API-Key" # API key header name
    auth_key_value: str = ""         # API key value


class TestRequest(BaseModel):
    """One test case for the automated suite."""
    name: str
    method: str = "GET"
    url: str
    expected_status: int = 200
    response_time_ms: float = 5000
    required_fields: list[str] = []
    body: Any = None
    headers: dict[str, str] = {}
    params: dict[str, str] = {}
    tags: list[str] = []
    auth_type: str = "none"
    auth_token: str = ""
    auth_username: str = ""
    auth_password: str = ""
    auth_key_name: str = "X-API-Key"
    auth_key_value: str = ""


# ── helpers ───────────────────────────────────────────────────────────────────

def _build_auth_headers(
    auth_type: str,
    token: str = "",
    username: str = "",
    password: str = "",
    key_name: str = "X-API-Key",
    key_value: str = "",
) -> dict[str, str]:
    """Convert auth fields into request headers."""
    if auth_type == "bearer" and token:
        return {"Authorization": f"Bearer {token}"}
    if auth_type == "basic" and username:
        import base64
        creds = base64.b64encode(f"{username}:{password}".encode()).decode()
        return {"Authorization": f"Basic {creds}"}
    if auth_type == "api_key" and key_value:
        return {key_name: key_value}
    return {}


def _safe_json(text: str) -> Any:
    try:
        return json.loads(text)
    except Exception:
        return None


# ── routes ────────────────────────────────────────────────────────────────────

@app.get("/")
def home():
    return {"message": "APIForge backend running", "docs": "/docs"}


@app.post("/fire")
def fire(req: FireRequest):
    """
    Send a single live HTTP request and return the full response —
    status, headers, body, timing. Like Postman's Send button.
    """
    # Merge explicit headers with auth headers
    headers: dict[str, str] = {**req.headers}
    headers.update(_build_auth_headers(
        req.auth_type, req.auth_token,
        req.auth_username, req.auth_password,
        req.auth_key_name, req.auth_key_value,
    ))

    try:
        t0 = time.perf_counter()
        resp = _req.request(
            method=req.method.upper(),
            url=req.url,
            headers=headers,
            params=req.params or {},
            json=req.body if req.body is not None else None,
            timeout=30,
            allow_redirects=True,
        )
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)

    except _req.exceptions.ConnectionError as e:
        raise HTTPException(status_code=502, detail=f"Connection error: {e}")
    except _req.exceptions.Timeout:
        raise HTTPException(status_code=504, detail="Request timed out (30s)")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    # Parse response body
    content_type = resp.headers.get("Content-Type", "")
    body_json = _safe_json(resp.text)

    return {
        "status_code": resp.status_code,
        "elapsed_ms": elapsed_ms,
        "headers": dict(resp.headers),
        "content_type": content_type,
        "body_raw": resp.text[:50_000],        # cap at 50 KB
        "body_json": body_json,
        "ok": resp.ok,
        "url": resp.url,
        "redirected": len(resp.history) > 0,
    }


@app.post("/run-tests")
def run_tests(tests: list[TestRequest]):
    """Run the full test suite through the agent and return a report."""
    if not tests:
        raise HTTPException(status_code=400, detail="No tests provided")

    # Inject auth into headers before passing to agent
    test_data = []
    for t in tests:
        d = t.model_dump()
        auth_h = _build_auth_headers(
            t.auth_type, t.auth_token,
            t.auth_username, t.auth_password,
            t.auth_key_name, t.auth_key_value,
        )
        d["headers"] = {**t.headers, **auth_h}
        # Remove auth fields — agent doesn't need them
        for key in ("auth_type","auth_token","auth_username","auth_password","auth_key_name","auth_key_value"):
            d.pop(key, None)
        test_data.append(d)

    Path("tests").mkdir(exist_ok=True)
    Path("tests/ui_tests.json").write_text(json.dumps(test_data, indent=2))

    try:
        agent = APITestingAgent(
            testfile="tests/ui_tests.json",
            max_concurrency=5,
            json_report="reports/report.json",
            html_report="reports/report.html",
        )
        agent.run()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Agent error: {exc}")

    report_path = Path("reports/report.json")
    if not report_path.exists():
        raise HTTPException(status_code=500, detail="Report not generated")

    report = json.loads(report_path.read_text())

    passed = failed = errors = 0
    for r in report.get("results", []):
        s = r.get("status", "")
        if s == "PASSED":   passed += 1
        elif s == "FAILED": failed += 1
        else:               errors += 1

    return {
        "passed": passed,
        "failed": failed,
        "errors": errors,
        "total_tests": len(report.get("results", [])),
        "pass_rate": report.get("summary", {}).get("pass_rate", "0%"),
        "generated_at": report.get("generated_at", ""),
        "results": report.get("results", []),
        "failures": report.get("failures", []),
    }