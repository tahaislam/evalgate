"""Distribution check: statistical drift vs a stored baseline.

Compares per-class output shares against the blessed baseline and enforces a
ceiling on the unknown/other rate. This is the check that catches an upstream
input shift a golden-set-only approach silently misses. All comparisons are
strict `>`: a class sitting exactly at the threshold passes.
"""

from __future__ import annotations

from ..loader import DataError
from ..models import CheckResult
from .base import CheckContext, resolve_status


def compute_shares(outputs: list[dict], field: str, classes: list, unknown_label: str) -> dict[str, float]:
    """Percentage share per class over the output rows; values outside
    `classes` (including missing) are counted under `unknown_label`."""
    if not outputs:
        raise DataError("cannot compute a distribution over zero rows")
    counts = {c: 0 for c in classes}
    counts[unknown_label] = 0
    for row in outputs:
        value = row.get(field)
        counts[value if value in counts and value != unknown_label else unknown_label] += 1
    n = len(outputs)
    return {k: round(100.0 * v / n, 4) for k, v in counts.items()}


class DistributionCheck:
    name = "distribution"

    def run(self, ctx: CheckContext) -> CheckResult:
        opts = ctx.cfg.options
        fld = ctx.cfg.field
        classes = opts["classes"]
        unknown_label = opts["unknown_label"]
        max_delta = opts["max_class_delta_pts"]
        max_unknown = opts["max_unknown_pct"]

        baseline_dist = ctx.baseline.get("distribution", {}).get(fld)
        if not isinstance(baseline_dist, dict):
            raise DataError(
                f"baseline has no distribution for field {fld!r} — "
                "run `assay baseline` on a known-good run first"
            )

        shares = compute_shares(ctx.outputs, fld, classes, unknown_label)
        deltas = {c: shares[c] - float(baseline_dist.get(c, 0.0)) for c in classes}
        breaches = [c for c in classes if abs(deltas[c]) > max_delta]
        unknown_pct = shares[unknown_label]
        unknown_breach = max_unknown is not None and unknown_pct > max_unknown

        status, blocking = resolve_status(bool(breaches) or unknown_breach, ctx.cfg.on_fail)

        worst = max(classes, key=lambda c: abs(deltas[c]))
        parts = [
            f"{worst}: {float(baseline_dist.get(worst, 0.0)):.1f}% -> {shares[worst]:.1f}% "
            f"(delta {abs(deltas[worst]):.1f}pts vs {max_delta:g}pts allowed)"
        ]
        unknown_part = f"{unknown_label} at {unknown_pct:.1f}%"
        if max_unknown is not None:
            unknown_part += f" (ceiling {max_unknown:g}%)"
        parts.append(unknown_part)
        prefix = "largest shift " if not breaches else ""
        summary = prefix + "; ".join(parts)

        details = {"shares": shares, "deltas": deltas, "breaches": breaches, "unknown_pct": unknown_pct}
        return CheckResult(self.name, status, summary, blocking, details)
