assay — Context & Design Brief
> **Purpose.** A portable primer for any session (human or coding agent) building this
> project. It captures what the tool is, the specific market gap it occupies, the four
> check families, the vendor-neutral execution model, the first real use case, and the
> scope discipline — so implementation is built on validated ground, not aspiration.
>
> **Working name:** `assay` (placeholder — a single configurable package token; rename is cheap).
> **Status:** pre-implementation. This document is a design brief, not a description of
> existing code. Nothing here is "built" yet.
---
1. What assay is (one paragraph)
A vendor-neutral, data-pipeline-native CLI and Python library that regression-tests
LLM-enriched data columns at merge time. The one-line framing: "dbt tests / Datafold,
but for non-deterministic, LLM-generated columns." It catches the silent quality
degradation that happens when a prompt changes, a model version is bumped (often
silently, by the provider), or the upstream input distribution shifts — none of which
throw an error, and all of which leave the pipeline green while the data quietly rots.
It is a developer tool — a declarative config + a CLI + a library — not a UI/SaaS.
The config file is the product surface, the same ergonomics as a dbt test or a pytest.
2. The problem
LLM steps increasingly write columns inside data pipelines (classification, entity
extraction, enrichment). Two existing tool categories each cover half the problem and
neither covers the middle:
Deterministic data tests (dbt tests, Great Expectations, Soda) assume same-input →
same-output. They can catch a malformed value or a bad enum, but they cannot evaluate
regression against a baseline of a non-deterministic generated value, nor statistical
drift in its distribution.
LLM eval platforms (Braintrust, promptfoo, DeepEval, LangSmith, etc.) handle
non-determinism well but are built for app developers instrumenting chatbots / RAG /
agents — traces, sessions, online scoring — not for data engineers working in
dbt / Airflow / Dagster against warehouse columns.
The gap assay occupies: data-pipeline-native + merge-time PR-blocking gate +
LLM-aware baseline regression. No existing product fuses all three.
3. The wedge / why it's defensible
Three properties, none of which an incumbent currently combines:
Data-engineering-native — runs where data engineers already work (CI for a dbt /
Airflow / Dagster repo), operates on columns / tables / files, not app traces.
Merge-time gate — a CLI that exits non-zero blocks the PR. The artifact being
gated is a change to the pipeline (prompt / model / playbook), before it ships.
LLM-aware baseline regression — golden-set and distribution baselines treat a
generated column as a first-class object with a baseline, so "did this change make
the data worse" becomes answerable for non-deterministic output.
The durable moat is vendor-neutrality on the evaluation/regression axis. Platform-native
gates (Snowflake Cortex, Databricks Mosaic, Fabric) will each guard their own surface;
the one thing none of them can structurally provide is cross-vendor neutrality — define
the bar once, enforce it against any model / provider / warehouse. That is the reason to
exist that an incumbent cannot copy.
Explicitly OUT of scope (do not build):
Runtime action-enforcement / agent firewalls / "block the action before it executes."
That axis needs deep privileged hooks into each platform's execution path, is not
neutralizable, and is platform-owned. assay is the evaluation/regression axis only.
A monitoring dashboard / SaaS UI. That surface collides with funded observability
incumbents (Arize, Monte Carlo) and is the wrong half to lead with.
4. The four check families
Each check emits `pass` / `warn` / `fail`. The gate's exit code is non-zero on any
blocking `fail`. `warn` is advisory and does not block.
Contract (deterministic — no LLM call needed). Output parses to the expected type;
enum membership (catches a hallucinated category outside the allowed set); required
fields present; referential integrity (an extracted ID / entity must resolve to a
controlled set — a catalog, a vocabulary, an ontology). This is the closest to existing
dbt tests, applied to generated output.
Golden (regression vs labeled truth). Run the enrichment over a small, hand-labeled
golden set; count how many outputs changed relative to the stored truth; `fail` if the
count exceeds a threshold. This is what catches a prompt edit or model bump degrading
known-correct cases.
Distribution (statistical). Compare the output-class distribution on a sample to a
stored baseline; `fail` if any class shifts beyond a threshold, or an "unknown / other"
rate exceeds a ceiling. This is the distinctive check: it catches the upstream
input shift that a golden-set-only approach silently misses (the gold inputs didn't
move, but the world did).
Budget. Cost and/or latency per row versus a ceiling. A new model can be correct and
still be a regression if it's materially slower or pricier at scale.
5. Execution model (the vendor-neutral part)
assay must not hard-depend on any single LLM SDK in its core. The user supplies a
runner — a command or a Python callable — that, given input rows, returns enriched
outputs. assay invokes the runner on (a) the golden inputs and (b) a sample of recent
inputs, then runs the four check families over the results. This keeps assay agnostic to
provider and platform (OpenAI / Anthropic / Snowflake Cortex / a local model — assay does
not know or care).
For v0.1, support a fixture mode first: assay reads pre-produced outputs + a golden file
a baseline file from disk, and runs the four checks + the CLI gate without making any
LLM call. This proves the check logic and the merge-gate mechanics end-to-end on day one.
The runner abstraction (re-run the LLM on change) is the next increment, not v0.1.
6. First real use case (the dogfood): QuantumLane GTFS alert classifier
QuantumLane is a personal production transit-data platform (Dagster orchestration +
PostgreSQL/PostGIS + FastAPI + Docker, ingesting TTC GTFS-Realtime feeds). It currently has
no LLM step. The first real integration target: an LLM step that classifies GTFS-RT
service alerts (free text) into `cause` / `severity` / `affected_routes`. assay guards
that generated column.
This is a deliberately good dogfood: it gives QuantumLane a purposeful LLM step (not an
LLM-for-its-own-sake bolt-on) and gives assay a real, non-toy column to guard, with a
clean contract (severity ∈ a fixed set), a natural golden set (hand-labeled alerts), and a
real distribution to baseline.
Important boundary: the QuantumLane integration is built later, in the QuantumLane
repo, not here. The assay repo only needs to (a) keep its runner/config design compatible
with being called over that column, and (b) document this as the first integration target.
Do not build the QuantumLane integration as part of assay v0.1.
7. Scope discipline (hard requirements)
Honest live / planned separation in the README and docs. No overclaiming. State what
works vs what's planned, plainly. (House style — same standard applied everywhere else
in this body of work.)
Thin slice over maximalism. Ship one working vertical slice, then iterate. Do not
over-engineer for scale or generality that doesn't exist yet. If a feature isn't needed
for the v0.1 fixture slice + CLI gate, it goes in `BACKLOG.md`, not in v0.1.
Evaluation/regression axis only. No runtime enforcement, no dashboard, no SaaS.
Vendor-neutral core. No required dependency on a specific LLM provider SDK.
Right-sized ambition. v0.1 is a credibility artifact and a candidate open-source tool,
demoable in a blog post and buildable solo at a few hours/week. It is not a funded
product — scope every decision to that reality.
8. Competitive landscape (so the build doesn't reinvent)
Know these; assay's position is the intersection none of them occupy.
Braintrust / promptfoo / DeepEval — strong CI-gated LLM eval, but app-developer
oriented (instrument your app / traces), not data-pipeline-native.
Datafold / Recce — the trusted PR-time data-diff gate for data engineers, but
not LLM-aware (diff deterministic SQL, no semantic / golden / distribution-of-
generated-output checks).
Paradime `dbt-llm-evals` / Elementary `ai_data_validation` — the closest existing
things: warehouse-native LLM-as-judge dbt packages. But they are monitoring /
expectation oriented, not golden-set baseline-regression merge gates, and they're
warehouse-coupled rather than neutral. These are the nearest fast-follow risk — watch them.
Monte Carlo Agent Observability / Snowflake AI Observability / Databricks Mosaic —
runtime monitoring and platform-native eval, not a merge-time gate, and single-vendor.
9. The demo (`assay-demo.jsx`)
An interactive concept demo exists (a single-file React artifact). It walks the problem
(a change that passes every existing check and still breaks the data) and the four check
families across three example domains (GTFS alerts, support tickets, biomedical extraction).
It is an illustration of intended behavior and surface — the numbers in it are fabricated
for the walkthrough. Use it to understand the intended check semantics and the gate's
"shape," not as a spec of real outputs. The real v0.1 produces real pass/fail from real
fixtures.
