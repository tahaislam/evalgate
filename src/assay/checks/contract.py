"""Contract check: deterministic, no LLM call.

Type parsing, required/non-null, and enum membership (catches a hallucinated
category outside the allowed set). Referential-integrity resolution against a
catalog/vocabulary is planned — see BACKLOG.md.
"""

from __future__ import annotations

from ..models import CheckResult
from .base import CheckContext, resolve_status, row_label

_TYPE_CHECKS = {
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
}


class ContractCheck:
    name = "contract"

    def run(self, ctx: CheckContext) -> CheckResult:
        opts = ctx.cfg.options
        fld = ctx.cfg.field
        violations = []
        for i, row in enumerate(ctx.outputs):
            value = row.get(fld)
            if value is None:
                if opts["required"]:
                    violations.append({"row": row_label(row, i), "reason": "missing required value", "value": None})
                continue
            if not _TYPE_CHECKS[opts["type"]](value):
                violations.append({"row": row_label(row, i), "reason": f"not a {opts['type']}", "value": value})
                continue
            if opts["allowed"] is not None and value not in opts["allowed"]:
                violations.append({"row": row_label(row, i), "reason": "outside allowed set", "value": value})

        status, blocking = resolve_status(bool(violations), ctx.cfg.on_fail)
        n = len(ctx.outputs)
        if violations:
            first = violations[0]
            summary = (
                f"{len(violations)} of {n} rows violate the contract "
                f"(e.g. row {first['row']}: {fld}={first['value']!r} {first['reason']})"
            )
        else:
            summary = f"all {n} rows well-formed"
            if opts["allowed"] is not None:
                summary += f"; {fld} within the allowed set"
        return CheckResult(self.name, status, summary, blocking, {"violations": violations[:10]})
