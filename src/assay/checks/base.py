"""The single interface every check family implements.

Checks are pure: they read a CheckContext and return a CheckResult. They must
not touch the filesystem or know how the output rows were produced — that is
the runner's job, and the separation is what keeps assay vendor-neutral.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from ..config import CheckConfig
from ..models import CheckResult, Status


@dataclass
class CheckContext:
    cfg: CheckConfig
    outputs: list[dict]
    golden: list[dict] = field(default_factory=list)
    baseline: dict[str, Any] = field(default_factory=dict)


class Check(Protocol):
    name: str

    def run(self, ctx: CheckContext) -> CheckResult: ...


def resolve_status(violated: bool, on_fail: str) -> tuple[Status, bool]:
    """Map a violation to (status, blocking) honoring the family's on_fail mode.

    `on_fail: warn` downgrades a would-be FAIL to an advisory WARN.
    WARN never blocks the gate.
    """
    if not violated:
        return Status.PASS, False
    if on_fail == "warn":
        return Status.WARN, False
    return Status.FAIL, True


def row_label(row: dict, index: int) -> str:
    """Human-readable identifier for a row in summaries."""
    return str(row.get("id", f"#{index}"))
