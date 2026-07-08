"""Read fixture data files: JSONL outputs, JSON golden sets and baselines."""

from __future__ import annotations

import json
from pathlib import Path


class DataError(Exception):
    """Missing or malformed data file. The CLI maps this to exit code 2."""


def load_jsonl(path: Path) -> list[dict]:
    path = Path(path)
    if not path.is_file():
        raise DataError(f"outputs file not found: {path}")
    rows = []
    for lineno, line in enumerate(path.read_text().splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise DataError(f"{path}:{lineno}: invalid JSON: {exc}") from exc
        if not isinstance(row, dict):
            raise DataError(f"{path}:{lineno}: each line must be a JSON object")
        rows.append(row)
    return rows


def load_golden(path: Path) -> list[dict]:
    path = Path(path)
    if not path.is_file():
        raise DataError(f"golden file not found: {path}")
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError as exc:
        raise DataError(f"{path}: invalid JSON: {exc}") from exc
    if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
        raise DataError(f"{path}: golden file must be a JSON array of objects")
    return data


def load_baseline(path: Path) -> dict:
    path = Path(path)
    if not path.is_file():
        raise DataError(
            f"baseline file not found: {path} — run `assay baseline` on a known-good run first"
        )
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError as exc:
        raise DataError(f"{path}: invalid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise DataError(f"{path}: baseline file must be a JSON object")
    return data
