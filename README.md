# ⚡ API Testing Agent

A fully async, AI-style REST API testing agent written in Python.  
Define tests in JSON or YAML — the agent runs them in parallel, validates every response, and produces rich console, JSON, and HTML reports.

---

## Project Structure

```
api_testing_agent/
│
├── agent/
│   ├── __init__.py
│   ├── api_agent.py          # Top-level orchestrator
│   ├── models.py             # Pydantic input/output models
│   ├── test_executor.py      # Async parallel HTTP execution
│   ├── response_validator.py # All assertion checks
│   └── report_generator.py  # Console + JSON + HTML reports
│
├── utils/
│   ├── __init__.py
│   ├── logger.py             # Colored console + file logging
│   └── config_loader.py     # JSON / YAML test file parser
│
├── tests/
│   └── sample_tests.json    # Ready-to-run example test suite
│
├── reports/                 # Generated reports land here
├── logs/                    # agent.log written here
│
├── main.py                  # CLI entry point
├── requirements.txt
└── README.md
```

---

## Quick Start

### 1. Clone / copy the project

```bash
cd api_testing_agent
```

### 2. Create a virtual environment

```bash
python -m venv .venv
source .venv/bin/activate        # macOS / Linux
.venv\Scripts\activate           # Windows
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Run against the sample tests

```bash
python main.py
```

---

## CLI Usage

```
python main.py [OPTIONS]

Options:
  --testfile,    -t   Path to test file  (default: tests/sample_tests.json)
  --concurrency, -c   Parallel requests  (default: 5)
  --json-out          JSON report path   (default: reports/report.json)
  --html-out          HTML report path   (default: reports/report.html)
  --fail-fast         Exit code 1 on any failure (useful in CI)
```

### Examples

```bash
# Run default sample suite
python main.py

# Custom test file
python main.py --testfile tests/my_api_tests.json

# High concurrency + CI mode
python main.py --testfile tests/smoke.json --concurrency 20 --fail-fast

# Custom output paths
python main.py --json-out ci/results.json --html-out ci/results.html
```

---

## Test Definition Format

### JSON

```json
[
  {
    "name": "Get Users",
    "method": "GET",
    "url": "https://api.example.com/users",
    "headers": {
      "Authorization": "Bearer YOUR_TOKEN"
    },
    "expected_status": 200,
    "response_time_ms": 2000,
    "required_fields": ["id", "name", "email"],
    "tags": ["smoke", "users"]
  },
  {
    "name": "Create User",
    "method": "POST",
    "url": "https://api.example.com/users",
    "body": {
      "name": "Alice",
      "email": "alice@example.com"
    },
    "expected_status": 201,
    "response_time_ms": 3000,
    "required_fields": ["id"],
    "expected_body": {
      "name": "Alice"
    }
  }
]
```

### YAML (requires `pyyaml`)

```yaml
- name: Get Users
  method: GET
  url: https://api.example.com/users
  expected_status: 200
  response_time_ms: 2000
  required_fields: [id, name, email]
  tags: [smoke]
```

### All Available Fields

| Field              | Type              | Default | Description                                      |
|--------------------|-------------------|---------|--------------------------------------------------|
| `name`             | string            | —       | **Required.** Human-readable test name           |
| `method`           | string            | `GET`   | HTTP verb: GET, POST, PUT, PATCH, DELETE, etc.   |
| `url`              | string            | —       | **Required.** Full URL including scheme          |
| `headers`          | object            | `{}`    | Request headers                                  |
| `params`           | object            | `{}`    | URL query parameters                             |
| `body`             | object / array    | `null`  | JSON request body                                |
| `expected_status`  | integer           | `200`   | Expected HTTP status code                        |
| `response_time_ms` | float             | `5000`  | Max acceptable response time (milliseconds)      |
| `required_fields`  | array of strings  | `[]`    | Keys that must appear in the response body       |
| `expected_body`    | object            | `null`  | Exact key-value assertions on the response body  |
| `tags`             | array of strings  | `[]`    | Labels for grouping / filtering                  |
| `skip`             | boolean           | `false` | Set `true` to skip this test                     |

---

## Output

### Console

Color-coded table printed after all tests complete:

```
  ✓ PASS  Get All Users                           200     312 ms
  ✓ PASS  Get Single User                         200     198 ms
  ✗ FAIL  Intentional Failure — Wrong Status      200     201 ms
           ↳ Expected status 404, got 200
```

### JSON Report (`reports/report.json`)

```json
{
  "generated_at": "2025-01-01T12:00:00+00:00",
  "summary": {
    "total_tests": 5,
    "passed": 4,
    "failed": 1,
    "errors": 0,
    "pass_rate": "80.0%"
  },
  "results": [ ... ],
  "failures": [
    {
      "test": "Intentional Failure",
      "reason": "Expected status 404, got 200"
    }
  ]
}
```

### HTML Report (`reports/report.html`)

A self-contained dark-themed HTML file — open directly in any browser. No server needed.

---

## Validation Checks

| Check              | Triggered when                             |
|--------------------|--------------------------------------------|
| `status_code`      | `expected_status` is set                   |
| `response_time`    | `response_time_ms` threshold is exceeded   |
| `required_field`   | Any field in `required_fields` is missing  |
| `expected_body`    | `expected_body` key-value mismatch         |

---

## Programmatic Usage

```python
from agent.api_agent import APITestingAgent

agent = APITestingAgent(
    testfile="tests/sample_tests.json",
    max_concurrency=10,
)
results = agent.run()

# Inspect results
for r in results:
    print(r.test_name, r.status, r.response_time_ms)
```

---

## CI/CD Integration

```yaml
# GitHub Actions example
- name: Run API Tests
  run: |
    pip install -r requirements.txt
    python main.py --testfile tests/smoke.json --fail-fast
```

---

## Architecture

```
main.py (CLI)
    └── APITestingAgent.run()
            ├── config_loader.load_test_cases()   → [TestCase]
            ├── test_executor.execute_tests()      → [TestResult]
            │       ├── httpx.AsyncClient (parallel requests)
            │       └── response_validator.validate_response()
            └── report_generator
                    ├── print_summary()            → console
                    ├── save_json_report()         → reports/report.json
                    └── save_html_report()         → reports/report.html
```

---

## Requirements

- Python **3.10+**
- `httpx` ≥ 0.27
- `pydantic` ≥ 2.7
- `pyyaml` ≥ 6.0 *(optional, for YAML test files)*
