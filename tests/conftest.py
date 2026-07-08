import json
import shutil
from pathlib import Path

import pytest

EXAMPLE_DIR = Path(__file__).resolve().parent.parent / "examples" / "gtfs_alerts"


@pytest.fixture
def example_config() -> Path:
    return EXAMPLE_DIR / "assay.yml"


@pytest.fixture
def clean_example(tmp_path) -> Path:
    """A copy of the GTFS example whose outputs match golden truth exactly:
    contract clean, zero golden flips, distribution equal to baseline,
    cost/latency within budget. `assay run` on it must exit 0."""
    for name in ("assay.yml", "golden.json", "baseline.json"):
        shutil.copy(EXAMPLE_DIR / name, tmp_path / name)
    golden = json.loads((EXAMPLE_DIR / "golden.json").read_text())
    lines = [
        json.dumps(
            {
                "id": row["id"],
                "input": row["input"],
                "severity": row["severity"],
                "cost_usd": 0.0021,
                "latency_ms": 700,
            }
        )
        for row in golden
    ]
    (tmp_path / "outputs.jsonl").write_text("\n".join(lines) + "\n")
    return tmp_path / "assay.yml"
