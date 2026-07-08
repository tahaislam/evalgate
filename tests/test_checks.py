import pytest

from assay.checks.base import CheckContext
from assay.checks.budget import BudgetCheck
from assay.checks.contract import ContractCheck
from assay.checks.distribution import DistributionCheck, compute_shares
from assay.checks.golden import GoldenCheck
from assay.config import CheckConfig
from assay.loader import DataError
from assay.models import Status


def make_ctx(family, options, outputs, golden=None, baseline=None, on_fail="fail", field="severity"):
    cfg = CheckConfig(family=family, enabled=True, on_fail=on_fail, field=field, options=options)
    return CheckContext(cfg=cfg, outputs=outputs, golden=golden or [], baseline=baseline or {})


CONTRACT_OPTS = {"type": "string", "allowed": ["low", "medium", "high"], "required": True}


class TestContract:
    def test_pass(self):
        rows = [{"id": "a", "severity": "low"}, {"id": "b", "severity": "high"}]
        result = ContractCheck().run(make_ctx("contract", CONTRACT_OPTS, rows))
        assert result.status is Status.PASS
        assert not result.blocking

    def test_enum_violation_fails_and_blocks(self):
        rows = [{"id": "a", "severity": "low"}, {"id": "b", "severity": "critical"}]
        result = ContractCheck().run(make_ctx("contract", CONTRACT_OPTS, rows))
        assert result.status is Status.FAIL
        assert result.blocking
        assert "critical" in result.summary

    def test_missing_required_value_fails(self):
        result = ContractCheck().run(make_ctx("contract", CONTRACT_OPTS, [{"id": "a"}]))
        assert result.status is Status.FAIL

    def test_missing_value_ok_when_not_required(self):
        opts = CONTRACT_OPTS | {"required": False}
        result = ContractCheck().run(make_ctx("contract", opts, [{"id": "a"}]))
        assert result.status is Status.PASS

    def test_type_violation(self):
        rows = [{"id": "a", "severity": 3}]
        result = ContractCheck().run(make_ctx("contract", CONTRACT_OPTS, rows))
        assert result.status is Status.FAIL

    def test_on_fail_warn_downgrades_and_never_blocks(self):
        rows = [{"id": "a", "severity": "critical"}]
        result = ContractCheck().run(make_ctx("contract", CONTRACT_OPTS, rows, on_fail="warn"))
        assert result.status is Status.WARN
        assert not result.blocking


GOLDEN_OPTS = {"key": "id", "max_changed": 1}
GOLDEN = [
    {"id": "a", "severity": "low"},
    {"id": "b", "severity": "medium"},
    {"id": "c", "severity": "high"},
]


class TestGolden:
    def test_pass_when_unchanged(self):
        result = GoldenCheck().run(make_ctx("golden", GOLDEN_OPTS, list(GOLDEN), golden=GOLDEN))
        assert result.status is Status.PASS

    def test_changed_at_threshold_passes(self):
        outputs = [{"id": "a", "severity": "medium"}] + GOLDEN[1:]
        result = GoldenCheck().run(make_ctx("golden", GOLDEN_OPTS, outputs, golden=GOLDEN))
        assert result.status is Status.PASS  # 1 changed, threshold 1: strict >

    def test_changed_over_threshold_fails(self):
        outputs = [
            {"id": "a", "severity": "medium"},
            {"id": "b", "severity": "high"},
            {"id": "c", "severity": "high"},
        ]
        result = GoldenCheck().run(make_ctx("golden", GOLDEN_OPTS, outputs, golden=GOLDEN))
        assert result.status is Status.FAIL
        assert "2/3" in result.summary

    def test_missing_output_row_counts_as_changed(self):
        outputs = [{"id": "a", "severity": "medium"}] + GOLDEN[2:]  # b missing, a changed
        result = GoldenCheck().run(make_ctx("golden", GOLDEN_OPTS, outputs, golden=GOLDEN))
        assert result.status is Status.FAIL
        assert "missing" in result.summary

    def test_golden_row_without_key_is_data_error(self):
        with pytest.raises(DataError, match="join key"):
            GoldenCheck().run(make_ctx("golden", GOLDEN_OPTS, [], golden=[{"severity": "low"}]))


DIST_OPTS = {
    "classes": ["low", "medium"],
    "max_class_delta_pts": 10,
    "unknown_label": "other",
    "max_unknown_pct": 10,
}


def dist_baseline(low, medium, other=0.0):
    return {"distribution": {"severity": {"low": low, "medium": medium, "other": other}}}


def rows_of(*severities):
    return [{"id": f"r{i}", "severity": s} for i, s in enumerate(severities)]


class TestDistribution:
    def test_pass_within_threshold(self):
        outputs = rows_of(*(["low"] * 5 + ["medium"] * 5))
        ctx = make_ctx("distribution", DIST_OPTS, outputs, baseline=dist_baseline(50.0, 50.0))
        assert DistributionCheck().run(ctx).status is Status.PASS

    def test_delta_exactly_at_threshold_passes(self):
        outputs = rows_of(*(["low"] * 6 + ["medium"] * 4))  # low 60% vs 50%: delta == 10
        ctx = make_ctx("distribution", DIST_OPTS, outputs, baseline=dist_baseline(50.0, 50.0))
        assert DistributionCheck().run(ctx).status is Status.PASS

    def test_delta_over_threshold_fails(self):
        outputs = rows_of(*(["low"] * 7 + ["medium"] * 3))  # low 70% vs 50%: delta 20
        ctx = make_ctx("distribution", DIST_OPTS, outputs, baseline=dist_baseline(50.0, 50.0))
        result = DistributionCheck().run(ctx)
        assert result.status is Status.FAIL
        assert "low" in result.details["breaches"]

    def test_unknown_at_ceiling_passes(self):
        outputs = rows_of(*(["low"] * 5 + ["medium"] * 4 + ["critical"]))  # other == 10%
        ctx = make_ctx("distribution", DIST_OPTS, outputs, baseline=dist_baseline(50.0, 40.0, 10.0))
        assert DistributionCheck().run(ctx).status is Status.PASS

    def test_unknown_over_ceiling_fails(self):
        outputs = rows_of(*(["low"] * 4 + ["medium"] * 4 + ["critical"] * 2))  # other == 20%
        ctx = make_ctx("distribution", DIST_OPTS, outputs, baseline=dist_baseline(40.0, 40.0, 20.0))
        result = DistributionCheck().run(ctx)
        assert result.status is Status.FAIL

    def test_missing_baseline_distribution_is_data_error(self):
        ctx = make_ctx("distribution", DIST_OPTS, rows_of("low"), baseline={})
        with pytest.raises(DataError, match="assay baseline"):
            DistributionCheck().run(ctx)

    def test_compute_shares_maps_unknowns(self):
        shares = compute_shares(rows_of("low", "critical", None), "severity", ["low"], "other")
        assert shares == {"low": pytest.approx(33.3333, abs=0.001), "other": pytest.approx(66.6667, abs=0.001)}

    def test_compute_shares_rejects_zero_rows(self):
        with pytest.raises(DataError, match="zero rows"):
            compute_shares([], "severity", ["low"], "other")


BUDGET_OPTS = {
    "cost_field": "cost_usd",
    "latency_field": "latency_ms",
    "max_cost_per_row": 0.0025,
    "max_avg_latency_ms": 1000,
}


class TestBudget:
    def test_within_budget_passes(self):
        rows = [{"cost_usd": 0.002, "latency_ms": 700}, {"cost_usd": 0.0021, "latency_ms": 800}]
        result = BudgetCheck().run(make_ctx("budget", BUDGET_OPTS, rows, on_fail="warn"))
        assert result.status is Status.PASS

    def test_cost_over_ceiling_warns_when_advisory(self):
        rows = [{"cost_usd": 0.003, "latency_ms": 700}]
        result = BudgetCheck().run(make_ctx("budget", BUDGET_OPTS, rows, on_fail="warn"))
        assert result.status is Status.WARN
        assert not result.blocking
        assert "cost" in result.details["breaches"]

    def test_latency_over_ceiling_blocks_when_on_fail_fail(self):
        rows = [{"cost_usd": 0.002, "latency_ms": 1500}]
        result = BudgetCheck().run(make_ctx("budget", BUDGET_OPTS, rows, on_fail="fail"))
        assert result.status is Status.FAIL
        assert result.blocking

    def test_at_ceiling_passes(self):
        rows = [{"cost_usd": 0.0025, "latency_ms": 1000}]
        result = BudgetCheck().run(make_ctx("budget", BUDGET_OPTS, rows, on_fail="fail"))
        assert result.status is Status.PASS  # strict >

    def test_missing_fields_are_skipped_not_failed(self):
        rows = [{"id": "a", "severity": "low"}]
        result = BudgetCheck().run(make_ctx("budget", BUDGET_OPTS, rows, on_fail="fail"))
        assert result.status is Status.PASS
        assert "not checked" in result.summary
