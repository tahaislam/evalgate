import json

from assay.cli import main


def test_example_gate_fails(example_config, capsys):
    rc = main(["run", "-c", str(example_config)])
    out = capsys.readouterr().out
    assert rc == 1
    assert "[FAIL] contract" in out
    assert "[FAIL] golden" in out
    assert "[FAIL] distribution" in out
    assert "[WARN] budget" in out
    assert "GATE: FAILED" in out


def test_clean_run_passes(clean_example, capsys):
    rc = main(["run", "-c", str(clean_example)])
    out = capsys.readouterr().out
    assert rc == 0
    assert "GATE: PASSED" in out


def test_missing_config_is_usage_error(tmp_path, capsys):
    rc = main(["run", "-c", str(tmp_path / "nope.yml")])
    assert rc == 2
    assert "error" in capsys.readouterr().err


def test_invalid_yaml_is_usage_error(tmp_path, capsys):
    bad = tmp_path / "assay.yml"
    bad.write_text("version: [unclosed")
    rc = main(["run", "-c", str(bad)])
    assert rc == 2


def test_missing_baseline_is_usage_error(clean_example, capsys):
    (clean_example.parent / "baseline.json").unlink()
    rc = main(["run", "-c", str(clean_example)])
    assert rc == 2
    assert "assay baseline" in capsys.readouterr().err


def test_baseline_blesses_a_shifted_distribution(clean_example, capsys):
    # Append extra non-golden rows so only the distribution shifts:
    # golden rows stay intact, all values stay inside the contract's enum.
    outputs = clean_example.parent / "outputs.jsonl"
    extra = [
        json.dumps({"id": f"extra-{i}", "severity": "high", "cost_usd": 0.0021, "latency_ms": 700})
        for i in range(8)
    ]
    outputs.write_text(outputs.read_text() + "\n".join(extra) + "\n")

    rc = main(["run", "-c", str(clean_example)])
    out = capsys.readouterr().out
    assert rc == 1
    assert "[FAIL] distribution" in out
    assert "[PASS] contract" in out
    assert "[PASS] golden" in out

    rc = main(["baseline", "-c", str(clean_example)])
    assert rc == 0
    baseline = json.loads((clean_example.parent / "baseline.json").read_text())
    assert baseline["n"] == 28
    assert baseline["distribution"]["severity"]["high"] > 30

    rc = main(["run", "-c", str(clean_example)])
    out = capsys.readouterr().out
    assert rc == 0
    assert "GATE: PASSED" in out
