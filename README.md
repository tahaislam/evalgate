# assay

**Merge-time regression gate for LLM-generated data columns.**
"dbt tests / Datafold, but for non-deterministic, LLM-written columns."

> `assay` is a working name (the repo is currently `evalgate`). Status: **v0.1 — fixture mode.**

LLM steps increasingly write columns inside data pipelines — classification,
entity extraction, enrichment. When a prompt changes, a provider silently bumps
a model, or the upstream input distribution shifts, nothing throws an error:
CI stays green while the data quietly rots. Deterministic data tests (dbt,
Great Expectations) can't evaluate regression of a non-deterministic value;
LLM eval platforms are built for app traces, not warehouse columns. assay is
the missing middle: a **declarative config + CLI** that runs four check
families against a baseline and **exits non-zero to block the PR**.

## What works today vs what's planned

**Live in v0.1:**

- The four check families, each behind one common interface:
  - **contract** — deterministic: type parsing, required/non-null, enum membership (catches a hallucinated category)
  - **golden** — regression vs a hand-labeled golden set (N changed vs truth over a threshold)
  - **distribution** — per-class drift vs a stored baseline + an unknown/other ceiling (catches the upstream shift a golden-only test misses)
  - **budget** — average cost and/or latency per row vs a ceiling
- Declarative YAML config (see `examples/gtfs_alerts/assay.yml`)
- **Fixture mode**: outputs, golden set, and baseline are read from disk — no LLM call is made
- `assay run` — runs the checks and gates: exit `0` pass, `1` blocking failure, `2` config/data error
- `assay baseline` — snapshots the current output distribution as the new baseline
- A worked GTFS-alert example with a planted regression, and a pytest suite

**Planned (see `BACKLOG.md` — none of this exists yet):**

- Command/callable runners that re-run *your* enrichment on change (the LLM is invoked by your code, never by assay's core)
- Referential-integrity contract checks (IDs must resolve to a catalog/vocabulary)
- PSI / chi-square drift scoring; budget-vs-baseline deltas; latency percentiles
- Multi-column configs, CSV/Parquet/warehouse readers, GitHub Action + PR-comment reporter
- First real integration (QuantumLane GTFS alert classifier) — built in that repo, not here

## Quick start

```bash
pip install -e '.[dev]'
assay run -c examples/gtfs_alerts/assay.yml
echo $?   # -> 1
```

The example plants a "model bump" regression in `outputs.jsonl` — one
hallucinated `critical` severity, four golden-set flips, and a 15-point drift
in the `low` class — so the gate fails honestly:

```
assay / column-guard (severity)
  [FAIL] contract      1 of 20 rows violate the contract (e.g. row alert-011: severity='critical' outside allowed set)
  [FAIL] golden        4/20 golden rows changed vs truth (threshold: 1)
  [FAIL] distribution  low: 55.0% -> 40.0% (delta 15.0pts vs 10pts allowed); other at 5.0% (ceiling 5%)
  [WARN] budget        avg cost $0.0028/row exceeds ceiling $0.0025; avg latency 783ms within ceiling 1200ms
GATE: FAILED — 3 blocking failure(s)
```

In CI, that non-zero exit is the whole product: the PR that would have shipped
the regression does not merge. Fix `outputs.jsonl` to match the golden truth
and the same command exits `0`.

## Configuration

One config guards one column. Paths are relative to the config file.
`examples/gtfs_alerts/assay.yml` is a fully annotated example. The essentials:

```yaml
version: 1
column:
  name: severity            # every check's `field` defaults to this
data:
  outputs: outputs.jsonl    # enriched rows from the run being gated (JSONL)
  golden: golden.json       # hand-labeled truth (JSON array)
  baseline: baseline.json   # blessed distribution, written by `assay baseline`
runner:
  mode: fixture             # v0.1 supports fixture mode only
checks:
  contract:     { allowed: [low, medium, high], on_fail: fail }
  golden:       { max_changed: 1, on_fail: fail }
  distribution: { classes: [low, medium, high], max_class_delta_pts: 10, max_unknown_pct: 5, on_fail: fail }
  budget:       { max_cost_per_row: 0.0025, on_fail: warn }
```

### Semantics that matter

- **`warn` never blocks.** `on_fail: warn` makes a family advisory: a breach is
  reported but the gate still passes.
- **Exit codes:** `0` all checks passed (warns allowed) · `1` at least one
  blocking failure · `2` config or data error. "The gate failed" and "you
  misconfigured assay" are deliberately distinguishable in CI.
- **Thresholds are strict `>`.** A class that moves *exactly*
  `max_class_delta_pts` passes; one tenth of a point more fails. Same for all
  other ceilings.
- **A golden row missing from the outputs counts as changed.** Truth you can no
  longer confirm is a regression, not a pass.

### Baselines: handle with care

`assay baseline` blesses **whatever the current outputs are**. Pointed at a bad
run, it enshrines the drift. Only run it on a known-good run, review the diff
to `baseline.json` like any other code change, and commit it.

## Design constraints

- **Vendor-neutral core.** assay's core has no dependency on any LLM provider
  SDK, and never will. Models are reached through the runner seam (your
  command / your callable — planned), so the same gate works against any
  provider, platform, or a local model.
- **Evaluation/regression axis only.** No runtime enforcement, no dashboard,
  no SaaS. The artifact being gated is a change to the pipeline, at merge time.

## Development

```bash
pip install -e '.[dev]'
pytest
```

See `PLAN.md` for the v0.1 design, `BACKLOG.md` for what's deferred, and
`CONTEXT.md` for the full design brief.
