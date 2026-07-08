"""Budget check: cost and/or latency per row versus a ceiling.

A new model can be correct and still be a regression if it is materially
slower or pricier at scale. v0.1 checks means against config ceilings;
budget-vs-baseline deltas and latency percentiles are in BACKLOG.md.
"""

from __future__ import annotations

from ..models import CheckResult
from .base import CheckContext, resolve_status


def _mean(rows: list[dict], field: str) -> tuple[float | None, int]:
    values = [
        row[field]
        for row in rows
        if isinstance(row.get(field), (int, float)) and not isinstance(row.get(field), bool)
    ]
    if not values:
        return None, 0
    return sum(values) / len(values), len(values)


class BudgetCheck:
    name = "budget"

    def run(self, ctx: CheckContext) -> CheckResult:
        opts = ctx.cfg.options
        parts, breaches = [], []
        details = {}

        avg_cost, n_cost = _mean(ctx.outputs, opts["cost_field"])
        ceiling_cost = opts["max_cost_per_row"]
        if ceiling_cost is not None:
            if avg_cost is None:
                parts.append(f"no {opts['cost_field']} data in outputs; cost not checked")
            else:
                over = avg_cost > ceiling_cost
                if over:
                    breaches.append("cost")
                parts.append(
                    f"avg cost ${avg_cost:.4f}/row {'exceeds' if over else 'within'} "
                    f"ceiling ${ceiling_cost:.4f}"
                )
                details["avg_cost_per_row"] = avg_cost

        avg_latency, n_latency = _mean(ctx.outputs, opts["latency_field"])
        ceiling_latency = opts["max_avg_latency_ms"]
        if ceiling_latency is not None:
            if avg_latency is None:
                parts.append(f"no {opts['latency_field']} data in outputs; latency not checked")
            else:
                over = avg_latency > ceiling_latency
                if over:
                    breaches.append("latency")
                parts.append(
                    f"avg latency {avg_latency:.0f}ms {'exceeds' if over else 'within'} "
                    f"ceiling {ceiling_latency:.0f}ms"
                )
                details["avg_latency_ms"] = avg_latency

        status, blocking = resolve_status(bool(breaches), ctx.cfg.on_fail)
        details["breaches"] = breaches
        details["rows_with_cost"] = n_cost
        details["rows_with_latency"] = n_latency
        return CheckResult(self.name, status, "; ".join(parts), blocking, details)
