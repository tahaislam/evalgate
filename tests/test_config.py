import pytest

from assay.config import ConfigError, load_config

MINIMAL = """\
version: 1
column:
  name: severity
data:
  outputs: outputs.jsonl
  golden: golden.json
  baseline: baseline.json
checks:
  golden:
    max_changed: 1
"""


def write_config(tmp_path, text):
    path = tmp_path / "assay.yml"
    path.write_text(text)
    return path


def test_example_config_loads(example_config):
    cfg = load_config(example_config)
    assert cfg.column_name == "severity"
    assert cfg.runner_mode == "fixture"
    assert set(cfg.checks) == {"contract", "golden", "distribution", "budget"}
    assert all(c.enabled for c in cfg.checks.values())
    assert cfg.checks["budget"].on_fail == "warn"
    assert cfg.outputs_path.is_file()
    assert cfg.golden_path.is_file()
    assert cfg.baseline_path.is_file()


def test_field_defaults_to_column_name(tmp_path):
    cfg = load_config(write_config(tmp_path, MINIMAL))
    assert cfg.checks["golden"].field == "severity"


def test_explicit_field_overrides_default(tmp_path):
    text = MINIMAL.replace("    max_changed: 1", "    max_changed: 1\n    field: cause")
    cfg = load_config(write_config(tmp_path, text))
    assert cfg.checks["golden"].field == "cause"


def test_missing_config_file(tmp_path):
    with pytest.raises(ConfigError, match="not found"):
        load_config(tmp_path / "nope.yml")


def test_bad_version(tmp_path):
    with pytest.raises(ConfigError, match="version"):
        load_config(write_config(tmp_path, MINIMAL.replace("version: 1", "version: 2")))


def test_missing_column_name(tmp_path):
    with pytest.raises(ConfigError, match="column.name"):
        load_config(write_config(tmp_path, MINIMAL.replace("  name: severity", "  description: x")))


def test_planned_runner_mode_rejected(tmp_path):
    text = MINIMAL + "runner:\n  mode: command\n"
    with pytest.raises(ConfigError, match="planned"):
        load_config(write_config(tmp_path, text))


def test_bad_on_fail(tmp_path):
    text = MINIMAL.replace("    max_changed: 1", "    max_changed: 1\n    on_fail: explode")
    with pytest.raises(ConfigError, match="on_fail"):
        load_config(write_config(tmp_path, text))


def test_unknown_check_family(tmp_path):
    text = MINIMAL + "  vibes:\n    enabled: true\n"
    with pytest.raises(ConfigError, match="vibes"):
        load_config(write_config(tmp_path, text))


def test_unknown_option_key_is_caught(tmp_path):
    text = MINIMAL.replace("    max_changed: 1", "    max_change: 1")
    with pytest.raises(ConfigError, match="max_change"):
        load_config(write_config(tmp_path, text))


def test_distribution_requires_classes(tmp_path):
    text = MINIMAL + "  distribution:\n    max_class_delta_pts: 10\n"
    with pytest.raises(ConfigError, match="classes"):
        load_config(write_config(tmp_path, text))


def test_unknown_label_cannot_be_a_class(tmp_path):
    text = MINIMAL + (
        "  distribution:\n"
        "    classes: [low, other]\n"
        "    max_class_delta_pts: 10\n"
    )
    with pytest.raises(ConfigError, match="unknown_label"):
        load_config(write_config(tmp_path, text))


def test_budget_requires_a_ceiling(tmp_path):
    text = MINIMAL + "  budget:\n    cost_field: cost_usd\n"
    with pytest.raises(ConfigError, match="ceiling"):
        load_config(write_config(tmp_path, text))


def test_all_checks_disabled_rejected(tmp_path):
    text = MINIMAL.replace("    max_changed: 1", "    max_changed: 1\n    enabled: false")
    with pytest.raises(ConfigError, match="no checks"):
        load_config(write_config(tmp_path, text))
