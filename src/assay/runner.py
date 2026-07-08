"""The runner seam: how enriched rows are produced.

v0.1 ships FixtureRunner only: it reads pre-produced outputs from disk and
never calls a model. Command/callable runners (re-running the enrichment on
change) are planned — see BACKLOG.md. The check families never know which
runner produced the rows; that is the vendor-neutrality guarantee.
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from .config import AssayConfig, ConfigError
from .loader import load_jsonl


class Runner(Protocol):
    def produce(self, inputs: list[dict]) -> list[dict]:
        """Given input rows, return enriched output rows."""
        ...


class FixtureRunner:
    """Fixture mode: the enriched rows already exist on disk; `inputs` is unused."""

    def __init__(self, outputs_path: Path):
        self.outputs_path = outputs_path

    def produce(self, inputs: list[dict]) -> list[dict]:
        return load_jsonl(self.outputs_path)


def build_runner(cfg: AssayConfig) -> Runner:
    if cfg.runner_mode == "fixture":
        return FixtureRunner(cfg.outputs_path)
    raise ConfigError(f"unsupported runner mode: {cfg.runner_mode!r}")
