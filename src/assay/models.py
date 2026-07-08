"""Core result types shared by the check families, the report, and the CLI."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Status(str, Enum):
    PASS = "pass"
    WARN = "warn"
    FAIL = "fail"


@dataclass
class CheckResult:
    name: str
    status: Status
    summary: str
    blocking: bool
    details: dict = field(default_factory=dict)


@dataclass
class RunReport:
    column: str
    results: list[CheckResult]

    @property
    def gate_failed(self) -> bool:
        return any(r.status is Status.FAIL and r.blocking for r in self.results)
