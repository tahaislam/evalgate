"""assay CLI: `assay run` (the merge gate) and `assay baseline`.

Exit codes: 0 = all checks passed (warns are advisory and never block),
1 = at least one blocking failure (the gate), 2 = config or data error.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .checks import REGISTRY
from .checks.base import CheckContext
from .checks.distribution import compute_shares
from .config import AssayConfig, ConfigError, load_config
from .loader import DataError, load_baseline, load_golden
from .models import RunReport
from .report import render
from .runner import build_runner


def _load_outputs(cfg: AssayConfig) -> list[dict]:
    outputs = build_runner(cfg).produce([])
    if not outputs:
        raise DataError(f"outputs file contains no rows: {cfg.outputs_path}")
    return outputs


def _cmd_run(cfg: AssayConfig) -> int:
    outputs = _load_outputs(cfg)

    golden_cfg = cfg.checks.get("golden")
    golden = load_golden(cfg.golden_path) if golden_cfg and golden_cfg.enabled else []

    dist_cfg = cfg.checks.get("distribution")
    baseline = load_baseline(cfg.baseline_path) if dist_cfg and dist_cfg.enabled else {}

    results = []
    for family, check_cls in REGISTRY.items():
        check_cfg = cfg.checks.get(family)
        if check_cfg is None or not check_cfg.enabled:
            continue
        ctx = CheckContext(cfg=check_cfg, outputs=outputs, golden=golden, baseline=baseline)
        results.append(check_cls().run(ctx))

    report = RunReport(column=cfg.column_name, results=results)
    print(render(report))
    return 1 if report.gate_failed else 0


def _cmd_baseline(cfg: AssayConfig) -> int:
    dist_cfg = cfg.checks.get("distribution")
    if dist_cfg is None:
        raise ConfigError(
            "`assay baseline` needs a checks.distribution block (field/classes) "
            "to know what to snapshot"
        )
    outputs = _load_outputs(cfg)
    opts = dist_cfg.options
    shares = compute_shares(outputs, dist_cfg.field, opts["classes"], opts["unknown_label"])
    payload = {
        "generated_from": cfg.outputs_path.name,
        "n": len(outputs),
        "distribution": {dist_cfg.field: shares},
    }
    cfg.baseline_path.write_text(json.dumps(payload, indent=2) + "\n")
    print(f"wrote baseline for {dist_cfg.field!r} over {len(outputs)} rows -> {cfg.baseline_path}")
    print("reminder: only baseline a known-good run — review the diff before committing it.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="assay",
        description="Merge-time regression gate for LLM-generated data columns.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for name, help_text in (
        ("run", "run the check families and gate (exit 1 on any blocking failure)"),
        ("baseline", "snapshot the current output distribution as the new baseline"),
    ):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("-c", "--config", default="assay.yml", help="path to the assay YAML config")

    args = parser.parse_args(argv)
    try:
        cfg = load_config(Path(args.config))
        if args.command == "run":
            return _cmd_run(cfg)
        return _cmd_baseline(cfg)
    except (ConfigError, DataError) as exc:
        print(f"assay: error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
