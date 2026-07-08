# PLAN.md — assay v0.1 (planning + scaffold)

## Context

This repo (`evalgate` on disk) becomes **assay**: a vendor-neutral, data-pipeline-native
CLI + Python library that **regression-tests LLM-generated data columns at merge time** —
"dbt tests / Datafold, but for non-deterministic, LLM-written columns." It catches silent
degradation (prompt edit, silent model bump, upstream input-distribution shift) that throws
no error and leaves the pipeline green while the data rots. The product surface is a
**declarative config + CLI** whose non-zero exit blocks a PR.

**Defensible because** (no incumbent combines all three): (1) data-engineering-native — runs
in CI over columns/tables/files, not app traces; (2) merge-time gate — blocks the *pipeline
change* before it ships; (3) LLM-aware baseline regression — golden + distribution baselines
make a generated column a first-class object with a baseline. The moat is **vendor-neutrality
on the evaluation/regression axis** (define the bar once, enforce against any model/provider/
warehouse) — structurally uncopyable by a platform-native gate.

**Out of scope (the one hard line):** runtime action-enforcement / agent firewalls. assay is
the *evaluation/regression axis only*. Also not building: a monitoring dashboard / SaaS UI.

This session is **planning + scaffold of the v0.1 thin slice only**. No QuantumLane
integration, no real LLM call, no over-engineering. The demo's numbers are illustrative, not a
spec. **Kill-criterion assessment: not triggered** — the demo shows fabricated figures; v0.1
produces a *real exit code from real fixtures* running the actual four-family logic, which is a
working tool and meaningfully more than the demo conveys. Recommendation: proceed.

**Confirmed decisions:** package/CLI = `assay` (repo/dir stays `evalgate`); config = **YAML**;
fixtures = **JSONL** enriched outputs + **JSON** golden/baseline; distribution check =
**per-class percentage-point delta + unknown/other ceiling**.

---

## 1. Repo / package structure (Python, `src` layout)

```
evalgate/                          # repo dir name unchanged
├── pyproject.toml                 # hatchling build; console_script `assay`
├── README.md                      # honest live/planned split
├── AGENTS.md                      # hand-curated; only non-obvious rules
├── BACKLOG.md                     # everything deferred out of v0.1
├── PLAN.md                        # this file, committed
├── CONTEXT.md                     # the portable design brief (ground truth)
├── demo/assay-demo.jsx            # the concept demo (illustrative numbers, not a spec)
├── src/assay/
│   ├── __init__.py                # __version__
│   ├── cli.py                     # argparse: `assay run`, `assay baseline`; owns exit code
│   ├── config.py                  # load + validate YAML -> typed dataclasses
│   ├── models.py                  # Status enum, CheckResult, RunReport
│   ├── loader.py                  # read JSONL outputs, JSON golden, JSON baseline
│   ├── runner.py                  # Runner protocol + FixtureRunner (v0.1)
│   ├── report.py                  # render results to terminal; compute gate verdict
│   └── checks/
│       ├── __init__.py            # registry: name -> Check class
│       ├── base.py                # the ONE interface (Check) + CheckContext
│       ├── contract.py            # ContractCheck
│       ├── golden.py              # GoldenCheck
│       ├── distribution.py        # DistributionCheck
│       └── budget.py              # BudgetCheck
├── examples/gtfs_alerts/
│   ├── assay.yml                  # the config (product surface)
│   ├── golden.json                # ~20 hand-labeled TTC alerts (truth)
│   ├── outputs.jsonl              # candidate run being gated (planted regression)
│   └── baseline.json              # blessed distribution baseline
└── tests/
    ├── test_config.py             # loader + validation errors
    ├── test_checks.py             # each family: pass / warn / fail paths
    └── test_cli.py                # exit 0 vs exit 1 on the example end-to-end
```

**Dependencies (minimal, vendor-neutral):** runtime = `PyYAML` only. Dev = `pytest`. CLI uses
stdlib `argparse` (no click/typer). **Core imports zero LLM provider SDKs** — that is a hard
invariant, not a v0.1 shortcut. Python target: **3.10+**.

---

## 2. Declarative config schema (YAML)

One config guards one column. Paths are relative to the config file's directory. `on_fail`
per family selects blocking (`fail`) vs advisory (`warn`).

```yaml
version: 1

column:
  name: severity
  description: "GTFS-RT service alert severity classification"

data:                       # where golden sets, baselines, and outputs live
  outputs: outputs.jsonl    # enriched rows (this run)
  golden: golden.json       # hand-labeled truth
  baseline: baseline.json   # distribution baseline (written by `assay baseline`)

runner:
  mode: fixture             # fixture (v0.1) | command | callable (planned)
  # command: "python classify.py"     # planned
  # callable: "myproject.enrich:run"  # planned

checks:
  contract:                 # deterministic — no LLM call
    enabled: true
    field: severity
    type: string
    allowed: [low, medium, high]   # enum membership (catches hallucinated category)
    required: true
    on_fail: fail
  golden:                   # regression vs labeled truth
    enabled: true
    key: id                 # join key outputs <-> golden
    field: severity
    max_changed: 1          # fail if more than N golden rows changed
    on_fail: fail
  distribution:             # statistical drift vs baseline
    enabled: true
    field: severity
    classes: [low, medium, high]
    max_class_delta_pts: 10 # fail if any class share moves > N pts vs baseline
    unknown_label: other    # any value outside `classes` counts here
    max_unknown_pct: 5      # fail if unknown/other share exceeds ceiling
    on_fail: fail
  budget:                   # cost/latency per row vs ceiling
    enabled: true
    cost_field: cost_usd
    latency_field: latency_ms
    max_cost_per_row: 0.0025
    max_avg_latency_ms: 1200
    on_fail: warn           # advisory by default (mirrors demo)
```

**baseline.json** (blessed distribution; regenerated by `assay baseline`):
```json
{ "generated_from": "outputs.jsonl", "n": 20,
  "distribution": { "severity": { "low": 55.0, "medium": 35.0, "high": 10.0, "other": 0.0 } } }
```
**golden.json**: `[{ "id": "alert-001", "input": "...", "severity": "low" }, ...]`
**outputs.jsonl**: one enriched record per line, e.g.
`{"id":"alert-001","input":"...","severity":"low","cost_usd":0.0021,"latency_ms":740}`

Budget checks against the **config ceiling** (CONTEXT: "versus a ceiling"); budget-vs-baseline
delta (the demo's "+34%") is deferred to BACKLOG.

---

## 3. The single check-family interface

`checks/base.py` defines one interface every family implements:

```python
class Status(str, Enum): PASS="pass"; WARN="warn"; FAIL="fail"

@dataclass
class CheckResult:
    name: str          # "contract" | "golden" | "distribution" | "budget"
    status: Status
    summary: str       # one-line human detail (the demo's "detail")
    blocking: bool     # True only if a FAIL on a fail-mode family
    details: dict      # structured extras for the report (counts, per-class deltas)

@dataclass
class CheckContext:    # everything any family might need, produced once per run
    cfg: dict          # this family's config block
    outputs: list[dict]
    golden: list[dict]
    baseline: dict

class Check(Protocol):
    name: str
    def run(self, ctx: CheckContext) -> CheckResult: ...
```

**How the four implement it (one real implementation each):**
- **ContractCheck** — per row: parse `field` to `type`, enforce `required`/non-null, enforce
  `allowed` membership. Count violations; `FAIL` if any (under `on_fail: fail`), else `PASS`.
  Summary names the count + an example offending value.
- **GoldenCheck** — build `{key: truth}` from golden; for each golden id present in outputs,
  compare `field`; count `changed`. `FAIL` if `changed > max_changed`. Summary: "N/M changed".
- **DistributionCheck** — compute class shares over outputs, mapping any value not in `classes`
  to `unknown_label`. `FAIL` if any `|share − baseline_share| > max_class_delta_pts` OR
  unknown share `> max_unknown_pct`. Summary: largest per-class delta + unknown %.
- **BudgetCheck** — mean `cost_field` per row and mean `latency_field`; `FAIL`/`WARN` if either
  exceeds its ceiling (per `on_fail`). Missing cost/latency fields → skip that sub-check.

`on_fail: warn` downgrades a would-be `FAIL` to `WARN` with `blocking=False`. The CLI exits
non-zero iff any result has `status==FAIL and blocking==True`. **`warn` never blocks.**

---

## 4. Runner abstraction + how fixture mode bypasses it

```python
class Runner(Protocol):
    def produce(self, inputs: list[dict]) -> list[dict]: ...   # input rows -> enriched rows
```

- **FixtureRunner (v0.1)** — ignores `inputs`; loads `data.outputs` (JSONL) from disk and
  returns it. No network, no LLM. This is the seam that proves the check + gate logic without
  any provider.
- **Planned (BACKLOG):** `CommandRunner` (shell out to `runner.command`, pipe inputs as JSONL,
  read JSONL back) and `CallableRunner` (`import module:func` from `runner.callable`). These are
  how assay *re-runs the LLM on change*.

The orchestrator: when `runner.mode == fixture`, skip runner invocation and load outputs
directly; otherwise it would call `runner.produce(golden_inputs + sampled_inputs)`. **The check
families are identical either way** — they operate on already-enriched rows and never know how
the rows were produced. That agnosticism is the vendor-neutrality guarantee, enforced in code.

---

## 5. v0.1 thin-slice scope

**Ships (LIVE):** `assay` package + pyproject + `assay` console script; YAML loader with
clear validation errors; the four families behind the one `Check` interface, one real
implementation each; FixtureRunner only; `assay run` (gate, non-zero exit) and `assay baseline`
(recompute + write `data.baseline`); the GTFS example that `assay run` executes **end-to-end
and actually fails** on a planted regression (hero: the demo's model-bump scenario — one
hallucinated `critical` severity → contract FAIL, plus golden flips over threshold); pytest
covering check paths + CLI exit codes; AGENTS.md, README (honest live/planned), BACKLOG.md.

**Deferred (→ BACKLOG.md):** CommandRunner/CallableRunner (real LLM re-run); referential-
integrity contract sub-check (catalog/ontology resolution); PSI/chi-square drift; budget-vs-
baseline delta + latency percentiles; multi-column / multi-golden configs; CSV/Parquet +
warehouse adapters; GitHub Action + PR-comment / JSON / SARIF reporters; rich/colorized output;
pydantic config schema; plugin system; the QuantumLane integration (built in its own repo).

---

## 6. Decisions I'm leaving to you

1. **License** — none yet (placeholder), or MIT / Apache-2.0? (I'll omit a LICENSE unless told.)
2. **Repo rename** `evalgate` → `assay` — deferred to you; I won't rename the GitHub repo.
3. **Min Python** — I'll target 3.10; say if you want 3.11/3.12.
4. **CLI framework** — stdlib `argparse` (zero extra deps); say if you'd prefer click/typer.
5. **Example fixture stance** — ship the **failing** hero scenario (recommended; proves the gate
   blocks). I'll also document how to flip it to passing. Want a passing variant committed too?
6. **Config validation depth** — lightweight hand-rolled checks in v0.1 (no pydantic). OK?
7. **`assay baseline` ergonomics** — writes in place to `data.baseline`. Prefer a `--out` flag
   instead of overwriting?
8. **Exact example thresholds** — mirror the demo's GTFS model-bump numbers (illustrative).

---

## 7. Final-review addendum (pre-implementation pass)

A critical re-read of the approved plan against CONTEXT.md and the demo surfaced the
following. None change scope; the refinements below are folded into the build.

**Findings (documented, no code change):**
- **PyPI collision** — `assay` is already taken on PyPI. Harmless for v0.1 (local
  `pip install -e .` only, never published), and the name is a placeholder by design.
  Noted in BACKLOG.md so publishing day isn't a surprise.
- **Baseline footgun** — `assay baseline` blesses whatever the *current* outputs are; pointed
  at a bad run it enshrines the drift. Inherent to baselining (a git-tracked artifact you
  regenerate deliberately). Mitigation: explicit README warning — *run it on a known-good run,
  review the diff, commit it.*
- **Threshold boundary semantics** — drift comparison is strict `>`: a class moving *exactly*
  `max_class_delta_pts` passes. Documented in README/config comments; the example fixture is
  tuned well past the boundary (≈15pt shift vs a 10pt threshold) so it fails unambiguously.
- **Demo-faithfulness note** — the demo shows distribution as `warn` in the model-bump
  scenario; the fixture makes it a blocking `fail` deliberately, to demonstrate the
  distinctive drift check actually gating a merge. `budget` stays `warn`, matching the demo.

**Ergonomic refinements (folded into the build, no new scope):**
- **`field` defaults to `column.name`** when a check block omits it — removes writing
  `severity` five times in one config.
- **Explicit exit-code contract:** `0` = all checks passed (or warns only), `1` = at least one
  blocking failure (the gate), `2` = config/usage error. Keeps "gate failed" distinct from
  "you misconfigured me"; documented in README and asserted in tests.

---

## Verification (end-to-end, day one)

After scaffold (Phase 3):
1. `pip install -e .` (or `pip install -e '.[dev]'`) in the repo.
2. `assay run -c examples/gtfs_alerts/assay.yml` → prints the four-check report and **exits 1**
   (contract violation + golden regression on the planted bad run); `echo $?` shows `1`.
3. Edit `outputs.jsonl` to the clean run (remove the `critical` row / golden flips) →
   `assay run ...` **exits 0**. Confirms the gate is data-driven, not hard-coded.
4. `assay baseline -c examples/gtfs_alerts/assay.yml` → rewrites `baseline.json` from current
   outputs; re-running `assay run` reflects the new baseline.
5. `pytest` → green (check families pass/warn/fail paths + CLI exit codes; no network).

---

## Status

This plan was reviewed and approved, and the v0.1 thin slice above has been scaffolded and
verified end-to-end (the GTFS example gates with exit 1; the test suite passes). The open
items in section 6 remain decisions for the maintainer.
