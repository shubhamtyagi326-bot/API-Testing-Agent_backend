"""
Report generator — produces console summary, JSON report, and HTML report
from a list of TestResult objects.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agent.models import TestResult, TestStatus
from utils.logger import get_logger

logger = get_logger(__name__)

_G = "\033[92m"; _R = "\033[91m"; _Y = "\033[93m"
_C = "\033[96m"; _B = "\033[1m";  _D = "\033[2m"; _X = "\033[0m"


# ── Console summary ───────────────────────────────────────────────────────────

def print_summary(results: list[TestResult]) -> None:
    total  = len(results)
    passed = sum(1 for r in results if r.status == TestStatus.PASSED)
    failed = sum(1 for r in results if r.status == TestStatus.FAILED)
    errors = sum(1 for r in results if r.status == TestStatus.ERROR)

    bar = "─" * 70
    print(f"\n{_B}{bar}{_X}")
    print(f"{_B}  API TEST REPORT{_X}")
    print(f"{_D}  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}{_X}")
    print(f"{_B}{bar}{_X}\n")

    for r in results:
        if r.status == TestStatus.PASSED:
            badge = f"{_G}✓ PASS{_X}"
        elif r.status == TestStatus.FAILED:
            badge = f"{_R}✗ FAIL{_X}"
        else:
            badge = f"{_Y}⚠ ERROR{_X}"

        time_str = f"{r.response_time_ms:.0f} ms" if r.response_time_ms else "—"
        code_str = str(r.http_status) if r.http_status else "—"
        print(f"  {badge}  {r.test_name:<42} {code_str:>5}  {time_str:>9}")

        for fail in r.failures:
            print(f"         {_D}↳ {fail.message}{_X}")
        if r.error:
            print(f"         {_D}↳ {r.error}{_X}")

    pct = f"{(passed / total * 100):.0f}%" if total else "—"
    print(f"\n{_B}{bar}{_X}")
    print(
        f"  Total: {_B}{total}{_X}   "
        f"Passed: {_G}{_B}{passed}{_X}   "
        f"Failed: {_R}{_B}{failed}{_X}   "
        f"Errors: {_Y}{_B}{errors}{_X}   "
        f"Pass rate: {_B}{pct}{_X}"
    )
    print(f"{_B}{bar}{_X}\n")


# ── JSON report ───────────────────────────────────────────────────────────────

def _build_payload(results: list[TestResult]) -> dict[str, Any]:
    total  = len(results)
    passed = sum(1 for r in results if r.status == TestStatus.PASSED)
    failed = sum(1 for r in results if r.status == TestStatus.FAILED)
    errors = sum(1 for r in results if r.status == TestStatus.ERROR)

    details = []
    for r in results:
        d: dict[str, Any] = {
            "test": r.test_name, "method": r.method, "url": r.url,
            "status": r.status.value,
            "http_status": r.http_status,
            "response_time_ms": r.response_time_ms,
            "tags": r.tags,
        }
        if r.failures:
            d["failures"] = [{"check": f.check, "message": f.message} for f in r.failures]
        if r.error:
            d["error"] = r.error
        details.append(d)

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": {
            "total_tests": total, "passed": passed,
            "failed": failed, "errors": errors,
            "pass_rate": f"{(passed / total * 100):.1f}%" if total else "0%",
        },
        "results": details,
        "failures": [
            {
                "test": r.test_name,
                "reason": r.failures[0].message if r.failures else r.error,
            }
            for r in results if r.status != TestStatus.PASSED
        ],
    }


def save_json_report(results: list[TestResult], output_path: str = "reports/report.json") -> Path:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(_build_payload(results), fh, indent=2)
    logger.info(f"JSON report saved → {path}")
    return path


# ── HTML report ───────────────────────────────────────────────────────────────

def save_html_report(results: list[TestResult], output_path: str = "reports/report.html") -> Path:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    payload   = _build_payload(results)
    summary   = payload["summary"]
    gen_at    = payload["generated_at"]

    rows_html = ""
    for r in results:
        if r.status == TestStatus.PASSED:
            badge, row_cls = '<span class="badge pass">PASS</span>', ""
        elif r.status == TestStatus.FAILED:
            badge, row_cls = '<span class="badge fail">FAIL</span>', ' class="fail-row"'
        else:
            badge, row_cls = '<span class="badge error">ERROR</span>', ' class="error-row"'

        reasons = "".join(f'<div class="reason">↳ {f.message}</div>' for f in r.failures)
        if r.error:
            reasons += f'<div class="reason">↳ {r.error}</div>'

        time_str = f"{r.response_time_ms:.0f} ms" if r.response_time_ms else "—"
        code_str = str(r.http_status) if r.http_status else "—"
        tags_html = " ".join(f'<span class="tag">{t}</span>' for t in (r.tags or []))

        rows_html += f"""
        <tr{row_cls}>
          <td>{badge}</td>
          <td><strong>{r.test_name}</strong>{reasons}</td>
          <td><code class="method">{r.method}</code></td>
          <td class="mono">{code_str}</td>
          <td class="mono">{time_str}</td>
          <td>{tags_html}</td>
        </tr>"""

    pass_pct = float(summary["pass_rate"].rstrip("%")) if summary["total_tests"] else 0
    rate_cls = "green" if pass_pct >= 80 else "red"

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>API Test Report</title>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;600&family=IBM+Plex+Sans:wght@300;400;600;700&display=swap');
    :root{{--bg:#0d0f14;--surface:#161921;--border:#252a35;--text:#e2e8f0;
          --muted:#64748b;--green:#22c55e;--red:#ef4444;--yellow:#f59e0b;
          --blue:#3b82f6;--purple:#a855f7;}}
    *{{box-sizing:border-box;margin:0;padding:0}}
    body{{font-family:'IBM Plex Sans',sans-serif;background:var(--bg);color:var(--text);min-height:100vh;padding:2rem}}
    header{{max-width:1100px;margin:0 auto 2.5rem;border-bottom:1px solid var(--border);padding-bottom:1.5rem}}
    header h1{{font-size:1.75rem;font-weight:700;letter-spacing:-0.02em;margin-bottom:.25rem}}
    .meta{{color:var(--muted);font-size:.85rem;font-family:'IBM Plex Mono',monospace}}
    .stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:1rem;max-width:1100px;margin:0 auto 2.5rem}}
    .stat-card{{background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:1.25rem 1.5rem}}
    .stat-card .label{{font-size:.75rem;color:var(--muted);text-transform:uppercase;letter-spacing:.08em;margin-bottom:.4rem}}
    .stat-card .value{{font-size:2rem;font-weight:700;font-family:'IBM Plex Mono',monospace}}
    .stat-card.green .value{{color:var(--green)}}.stat-card.red .value{{color:var(--red)}}
    .stat-card.yellow .value{{color:var(--yellow)}}.stat-card.blue .value{{color:var(--blue)}}
    .table-wrap{{max-width:1100px;margin:0 auto;background:var(--surface);border:1px solid var(--border);border-radius:12px;overflow:hidden}}
    table{{width:100%;border-collapse:collapse}}
    thead th{{padding:.9rem 1.25rem;text-align:left;font-size:.72rem;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);border-bottom:1px solid var(--border);background:#111318}}
    tbody tr{{border-bottom:1px solid var(--border);transition:background .15s}}
    tbody tr:last-child{{border-bottom:none}}
    tbody tr:hover{{background:#1a1e28}}
    tbody tr.fail-row{{background:rgba(239,68,68,.05)}}
    tbody tr.error-row{{background:rgba(245,158,11,.05)}}
    td{{padding:.85rem 1.25rem;vertical-align:top;font-size:.88rem}}
    .badge{{display:inline-block;padding:.2rem .65rem;border-radius:999px;font-size:.7rem;font-weight:700;font-family:'IBM Plex Mono',monospace;letter-spacing:.05em}}
    .badge.pass{{background:rgba(34,197,94,.15);color:var(--green)}}
    .badge.fail{{background:rgba(239,68,68,.15);color:var(--red)}}
    .badge.error{{background:rgba(245,158,11,.15);color:var(--yellow)}}
    .reason{{font-size:.78rem;color:var(--red);margin-top:.3rem;opacity:.85}}
    .method{{display:inline-block;padding:.15rem .5rem;border-radius:4px;background:rgba(59,130,246,.12);color:var(--blue);font-size:.75rem;font-family:'IBM Plex Mono',monospace;font-weight:600}}
    .mono{{font-family:'IBM Plex Mono',monospace}}
    .tag{{display:inline-block;padding:.1rem .45rem;border-radius:4px;background:rgba(168,85,247,.12);color:var(--purple);font-size:.7rem;margin-right:.25rem}}
    footer{{max-width:1100px;margin:2rem auto 0;text-align:center;color:var(--muted);font-size:.78rem;font-family:'IBM Plex Mono',monospace}}
  </style>
</head>
<body>
  <header>
    <h1>⚡ API Test Report</h1>
    <div class="meta">Generated at {gen_at}</div>
  </header>
  <div class="stats">
    <div class="stat-card blue"><div class="label">Total Tests</div><div class="value">{summary['total_tests']}</div></div>
    <div class="stat-card green"><div class="label">Passed</div><div class="value">{summary['passed']}</div></div>
    <div class="stat-card red"><div class="label">Failed</div><div class="value">{summary['failed']}</div></div>
    <div class="stat-card yellow"><div class="label">Errors</div><div class="value">{summary['errors']}</div></div>
    <div class="stat-card {rate_cls}"><div class="label">Pass Rate</div><div class="value">{summary['pass_rate']}</div></div>
  </div>
  <div class="table-wrap">
    <table>
      <thead><tr><th>Status</th><th>Test Name</th><th>Method</th><th>HTTP Code</th><th>Time</th><th>Tags</th></tr></thead>
      <tbody>{rows_html}</tbody>
    </table>
  </div>
  <footer>API Testing Agent &nbsp;·&nbsp; Python + requests</footer>
</body>
</html>"""

    path.write_text(html, encoding="utf-8")
    logger.info(f"HTML report saved → {path}")
    return path
