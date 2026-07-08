"""Load and validate the declarative YAML config (the product surface).

Validation is hand-rolled and lightweight for v0.1 — clear messages over
schema machinery (a pydantic schema is in BACKLOG.md). Every violation
raises ConfigError, which the CLI maps to exit code 2.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


class ConfigError(Exception):
    """Malformed or unsupported config. The CLI maps this to exit code 2."""


CHECK_FAMILIES = ("contract", "golden", "distribution", "budget")
_ON_FAIL_VALUES = ("fail", "warn")
_CONTRACT_TYPES = ("string", "integer", "number", "boolean")
_RUNNER_MODES_PLANNED = ("command", "callable")


@dataclass
class CheckConfig:
    """One check family's block. `options` holds validated family-specific keys."""

    family: str
    enabled: bool
    on_fail: str
    field: str
    options: dict[str, Any]


@dataclass
class AssayConfig:
    column_name: str
    column_description: str
    outputs_path: Path
    golden_path: Path
    baseline_path: Path
    runner_mode: str
    checks: dict[str, CheckConfig]


def _require_mapping(value: Any, where: str) -> dict:
    if not isinstance(value, dict):
        raise ConfigError(f"{where} must be a mapping")
    return value


def _require_str(mapping: dict, key: str, where: str) -> str:
    value = mapping.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{where}.{key} must be a non-empty string")
    return value


def _optional_number(mapping: dict, key: str, where: str) -> float | None:
    value = mapping.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(f"{where}.{key} must be a number")
    return float(value)


def _reject_unknown_keys(block: dict, known: set[str], where: str) -> None:
    unknown = set(block) - known
    if unknown:
        raise ConfigError(
            f"{where} has unknown option(s): {', '.join(sorted(unknown))} "
            f"(known: {', '.join(sorted(known))})"
        )


def _normalize_contract(block: dict, where: str) -> dict:
    type_ = block.get("type", "string")
    if type_ not in _CONTRACT_TYPES:
        raise ConfigError(f"{where}.type must be one of {_CONTRACT_TYPES}, got {type_!r}")
    allowed = block.get("allowed")
    if allowed is not None and (not isinstance(allowed, list) or not allowed):
        raise ConfigError(f"{where}.allowed must be a non-empty list when present")
    required = block.get("required", True)
    if not isinstance(required, bool):
        raise ConfigError(f"{where}.required must be true or false")
    return {"type": type_, "allowed": allowed, "required": required}


def _normalize_golden(block: dict, where: str) -> dict:
    key = block.get("key", "id")
    if not isinstance(key, str) or not key:
        raise ConfigError(f"{where}.key must be a non-empty string")
    max_changed = block.get("max_changed", 0)
    if isinstance(max_changed, bool) or not isinstance(max_changed, int) or max_changed < 0:
        raise ConfigError(f"{where}.max_changed must be an integer >= 0")
    return {"key": key, "max_changed": max_changed}


def _normalize_distribution(block: dict, where: str) -> dict:
    classes = block.get("classes")
    if not isinstance(classes, list) or not classes:
        raise ConfigError(f"{where}.classes must be a non-empty list")
    max_delta = _optional_number(block, "max_class_delta_pts", where)
    if max_delta is None:
        raise ConfigError(f"{where}.max_class_delta_pts is required")
    unknown_label = block.get("unknown_label", "other")
    if not isinstance(unknown_label, str) or not unknown_label:
        raise ConfigError(f"{where}.unknown_label must be a non-empty string")
    if unknown_label in classes:
        raise ConfigError(f"{where}.unknown_label {unknown_label!r} must not appear in classes")
    max_unknown = _optional_number(block, "max_unknown_pct", where)
    return {
        "classes": classes,
        "max_class_delta_pts": max_delta,
        "unknown_label": unknown_label,
        "max_unknown_pct": max_unknown,
    }


def _normalize_budget(block: dict, where: str) -> dict:
    cost_field = block.get("cost_field", "cost_usd")
    latency_field = block.get("latency_field", "latency_ms")
    for name, value in (("cost_field", cost_field), ("latency_field", latency_field)):
        if not isinstance(value, str) or not value:
            raise ConfigError(f"{where}.{name} must be a non-empty string")
    max_cost = _optional_number(block, "max_cost_per_row", where)
    max_latency = _optional_number(block, "max_avg_latency_ms", where)
    if max_cost is None and max_latency is None:
        raise ConfigError(
            f"{where} needs at least one ceiling (max_cost_per_row or max_avg_latency_ms)"
        )
    return {
        "cost_field": cost_field,
        "latency_field": latency_field,
        "max_cost_per_row": max_cost,
        "max_avg_latency_ms": max_latency,
    }


_FAMILY_KEYS = {
    "contract": {"type", "allowed", "required"},
    "golden": {"key", "max_changed"},
    "distribution": {"classes", "max_class_delta_pts", "unknown_label", "max_unknown_pct"},
    "budget": {"cost_field", "latency_field", "max_cost_per_row", "max_avg_latency_ms"},
}
_COMMON_KEYS = {"enabled", "on_fail", "field"}
_NORMALIZERS = {
    "contract": _normalize_contract,
    "golden": _normalize_golden,
    "distribution": _normalize_distribution,
    "budget": _normalize_budget,
}


def _parse_check(family: str, block: dict, default_field: str) -> CheckConfig:
    where = f"checks.{family}"
    _require_mapping(block, where)
    _reject_unknown_keys(block, _COMMON_KEYS | _FAMILY_KEYS[family], where)
    enabled = block.get("enabled", True)
    if not isinstance(enabled, bool):
        raise ConfigError(f"{where}.enabled must be true or false")
    on_fail = block.get("on_fail", "fail")
    if on_fail not in _ON_FAIL_VALUES:
        raise ConfigError(f"{where}.on_fail must be one of {_ON_FAIL_VALUES}, got {on_fail!r}")
    field = block.get("field", default_field)
    if not isinstance(field, str) or not field:
        raise ConfigError(f"{where}.field must be a non-empty string")
    options = _NORMALIZERS[family](block, where)
    return CheckConfig(family=family, enabled=enabled, on_fail=on_fail, field=field, options=options)


def load_config(path: Path) -> AssayConfig:
    path = Path(path)
    if not path.is_file():
        raise ConfigError(f"config file not found: {path}")
    try:
        raw = yaml.safe_load(path.read_text())
    except yaml.YAMLError as exc:
        raise ConfigError(f"config is not valid YAML: {exc}") from exc
    raw = _require_mapping(raw, "config")

    version = raw.get("version")
    if version != 1:
        raise ConfigError(f"config version must be 1, got {version!r}")

    column = _require_mapping(raw.get("column"), "column")
    column_name = _require_str(column, "name", "column")
    column_description = column.get("description", "")

    data = _require_mapping(raw.get("data"), "data")
    base_dir = path.parent
    paths = {}
    for key in ("outputs", "golden", "baseline"):
        paths[key] = base_dir / _require_str(data, key, "data")

    runner = raw.get("runner", {"mode": "fixture"})
    runner = _require_mapping(runner, "runner")
    mode = runner.get("mode", "fixture")
    if mode in _RUNNER_MODES_PLANNED:
        raise ConfigError(
            f"runner.mode {mode!r} is planned but not available in v0.1 — "
            "only 'fixture' mode is supported (see BACKLOG.md)"
        )
    if mode != "fixture":
        raise ConfigError(f"runner.mode must be 'fixture' in v0.1, got {mode!r}")

    checks_raw = _require_mapping(raw.get("checks"), "checks")
    unknown_families = set(checks_raw) - set(CHECK_FAMILIES)
    if unknown_families:
        raise ConfigError(
            f"unknown check family(ies): {', '.join(sorted(unknown_families))} "
            f"(known: {', '.join(CHECK_FAMILIES)})"
        )
    checks = {
        family: _parse_check(family, checks_raw[family], column_name)
        for family in CHECK_FAMILIES
        if family in checks_raw
    }
    if not any(c.enabled for c in checks.values()):
        raise ConfigError("no checks are enabled — the gate would be a no-op")

    return AssayConfig(
        column_name=column_name,
        column_description=column_description,
        outputs_path=paths["outputs"],
        golden_path=paths["golden"],
        baseline_path=paths["baseline"],
        runner_mode=mode,
        checks=checks,
    )
