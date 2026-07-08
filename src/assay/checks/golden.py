"""Golden check: regression vs hand-labeled truth.

Joins outputs to the golden set on a key and counts how many golden rows'
generated value changed relative to the stored truth. A golden row with no
matching output counts as changed — truth we can no longer confirm is a
regression, not a pass.
"""

from __future__ import annotations

from ..loader import DataError
from ..models import CheckResult
from .base import CheckContext, resolve_status


class GoldenCheck:
    name = "golden"

    def run(self, ctx: CheckContext) -> CheckResult:
        opts = ctx.cfg.options
        key, fld = opts["key"], ctx.cfg.field
        max_changed = opts["max_changed"]

        truth = {}
        for i, g in enumerate(ctx.golden):
            if key not in g:
                raise DataError(f"golden row {i} is missing join key {key!r}")
            if fld not in g:
                raise DataError(f"golden row {g[key]!r} is missing field {fld!r}")
            truth[g[key]] = g[fld]
        if not truth:
            raise DataError("golden set contains no rows")

        outputs_by_key = {row[key]: row for row in ctx.outputs if key in row}
        changed, missing = [], []
        for gid, expected in truth.items():
            row = outputs_by_key.get(gid)
            if row is None:
                missing.append(gid)
            elif row.get(fld) != expected:
                changed.append({"id": gid, "expected": expected, "got": row.get(fld)})

        total_changed = len(changed) + len(missing)
        status, blocking = resolve_status(total_changed > max_changed, ctx.cfg.on_fail)
        summary = f"{total_changed}/{len(truth)} golden rows changed vs truth (threshold: {max_changed})"
        if missing:
            summary += f"; {len(missing)} golden row(s) missing from outputs"
        details = {"changed": changed[:10], "missing": missing[:10], "golden_size": len(truth)}
        return CheckResult(self.name, status, summary, blocking, details)
