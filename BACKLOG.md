# BACKLOG.md

Deferred by design — v0.1 is the fixture slice + CLI gate, nothing more.
Roughly ordered by likely next value.

## Runners (the next increment)

- **CommandRunner** — shell out to `runner.command`, pipe input rows as JSONL
  on stdin, read enriched JSONL on stdout. This is how assay re-runs the
  user's enrichment (and therefore their LLM) when a prompt/model changes.
- **CallableRunner** — import `runner.callable` (`"module.path:func"`) and
  call it with input rows. Same seam, in-process.
- Golden-input re-runs: feed golden *inputs* through the runner and compare
  fresh outputs to truth (v0.1 compares pre-produced outputs only).
- Sampling recent production inputs for the distribution check.

## Check-family depth

- Contract: **referential integrity** — extracted IDs/entities must resolve to
  a controlled set (catalog, vocabulary, ontology).
- Distribution: PSI / chi-square scoring as an alternative to per-class
  point deltas; multi-field distributions.
- Golden: per-class tolerances; similarity-based comparison for free-text
  fields (exact match only in v0.1).
- Budget: deltas vs a cost/latency **baseline** (the demo's "+34%"), latency
  percentiles (p95), total-run budget.

## Surface

- Multi-column configs (one file guarding several generated columns).
- CSV / Parquet readers; warehouse readers (the column lives in a table, not
  a file).
- Reporters: JSON output, GitHub Action + PR-comment renderer, SARIF.
- `assay baseline --out` and golden-set management helpers.
- Pydantic-backed config schema with richer diagnostics.
- Colorized / rich terminal output.

## Ecosystem

- **QuantumLane GTFS alert classifier integration** — the first real dogfood.
  Built in the QuantumLane repo, not here; assay only keeps its runner/config
  design compatible.
- Packaging/publishing: `assay` is **taken on PyPI** — pick a distribution
  name (or publish under a different name) before any release.
- CI recipe docs (GitHub Actions job that runs `assay run` on PRs).

## Explicitly rejected (not backlog — out of scope, do not build)

- Runtime action-enforcement / agent firewalls ("block the action before it
  executes"). Platform-owned, not neutralizable. assay is evaluation/regression only.
- Monitoring dashboard / SaaS UI.
