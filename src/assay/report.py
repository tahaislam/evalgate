"""Render a run's results to the terminal. Plain text, CI-log friendly."""

from __future__ import annotations

from .models import RunReport, Status


def render(report: RunReport) -> str:
    lines = [f"assay / column-guard ({report.column})"]
    for r in report.results:
        lines.append(f"  [{r.status.value.upper():<4}] {r.name:<13} {r.summary}")
    blocking = sum(1 for r in report.results if r.status is Status.FAIL and r.blocking)
    warns = sum(1 for r in report.results if r.status is Status.WARN)
    if report.gate_failed:
        lines.append(f"GATE: FAILED — {blocking} blocking failure(s)")
    else:
        suffix = f" — {warns} advisory warning(s)" if warns else ""
        lines.append(f"GATE: PASSED{suffix}")
    return "\n".join(lines)
