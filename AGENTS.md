# AGENTS.md

Rules an agent will get wrong without being told. This is not a codebase tour —
read `CONTEXT.md` for the design brief and `PLAN.md` for the v0.1 design.

- **Vendor neutrality is a hard invariant.** Never add an LLM provider SDK
  (openai, anthropic, google-genai, boto3-for-bedrock, …) as a dependency or
  import anywhere under `src/assay/`. Models are only ever reached through the
  runner seam (`src/assay/runner.py`), and in v0.1 not even there.
- **Scope is the evaluation/regression axis only.** No runtime enforcement, no
  agent firewalls, no dashboard, no SaaS surface. If a feature is not needed
  for the current slice, add it to `BACKLOG.md` instead of implementing it.
- **The gate contract is load-bearing:** exit `0` = pass, `1` = blocking
  failure, `2` = config/data error. `warn` NEVER blocks. Tests assert all of
  this; do not change the codes or the warn semantics.
- **All thresholds compare strict `>`** — a value exactly at a threshold
  passes. Preserve this when editing checks; tests pin the boundaries.
- **`examples/gtfs_alerts/` is a hand-tuned fixture with planted regressions**
  (one hallucinated `critical`, 4 golden flips, a 15pt drift, cost over
  ceiling). `assay run` on it MUST exit 1 — do not "fix" the data; tests and
  the README transcript depend on it exactly as it is.
- **Checks are pure.** A check reads a `CheckContext` and returns a
  `CheckResult`; it must not touch the filesystem or know how the output rows
  were produced. File I/O lives in `loader.py`/`runner.py`, orchestration in
  `cli.py`.
- **Keep the README's live/planned split honest.** Shipping a feature means
  moving it to "live" in the same change; never list unimplemented behaviour
  as working.
- **Naming:** the package/CLI is `assay`; the repo directory and GitHub repo
  stay `evalgate`. Do not rename either. `assay` is already taken on PyPI —
  never publish under this name (rename first; tracked in `BACKLOG.md`).
- **No network in tests.** v0.1 is fixture-only; everything runs offline.
