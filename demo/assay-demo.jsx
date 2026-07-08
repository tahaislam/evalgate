import { useState, useEffect } from "react";
import {
  Check,
  X,
  AlertTriangle,
  Zap,
  RefreshCw,
  Pencil,
  Waves,
  GitPullRequest,
  Ban,
  Terminal,
} from "lucide-react";

// palette — continuous with the concept piece (same product identity)
const c = {
  bg: "#14161B",
  panel: "#1C1F27",
  code: "#0F1116",
  border: "#2A2E38",
  text: "#E7E9ED",
  muted: "#888F9C",
  faint: "#5A616E",
  signal: "#8893F2", // "where determinism breaks"
  pass: "#56C2A6",
  warn: "#DDA45E",
  fail: "#E26F66",
};
const mono =
  "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace";
const sans =
  "system-ui, -apple-system, Segoe UI, Roboto, Helvetica, Arial, sans-serif";
const sColor = { pass: c.pass, warn: c.warn, fail: c.fail };
const SIcon = ({ s, size = 13 }) =>
  s === "pass" ? <Check size={size} /> : s === "warn" ? <AlertTriangle size={size} /> : <X size={size} />;
const kindLabel = {
  contract: "hard contract",
  golden: "regression vs truth",
  dist: "statistical",
  budget: "budget",
};

// ---- the silent-failure series (GTFS model-bump story) ----
const driftSeries = [9, 10, 11, 9, 10, 8, 11, 10, 9, 12, 10, 9, 11, 10, 8, 11, 10, 12, 13, 14, 15, 16, 15, 17, 16, 17, 16, 18, 17, 16];
const BUMP = 18;

// ---- scenario content: domain × change ----
const changeMeta = {
  model: { label: "Model bumped", icon: RefreshCw, note: "new provider snapshot · prompt unchanged" },
  prompt: { label: "Prompt edited", icon: Pencil, note: "reworded instructions · model unchanged" },
  upstream: { label: "Upstream shift", icon: Waves, note: "new input types · your code unchanged" },
};

const domains = {
  gtfs: {
    label: "GTFS service alerts",
    column: "severity",
    allowed: "low · medium · high",
    goldenN: 20,
    branch: "feat/alert-classifier-tune",
    example: "“Line 501: minor delay near Broadview”",
    changes: {
      model: {
        checks: [
          { name: "contract", kind: "contract", status: "fail", detail: "1 row returned severity “critical” — outside the allowed set. Hallucinated enum." },
          { name: "golden", kind: "golden", status: "fail", detail: "3 / 20 labeled alerts changed label." },
          { name: "distribution", kind: "dist", status: "warn", detail: "Drift toward “high” past the 10pt threshold.", bars: { before: [55, 35, 10], after: [48, 35, 17], labels: ["low", "med", "high"] } },
          { name: "budget", kind: "budget", status: "warn", detail: "+34% cost / row on the new snapshot ($0.0021 → $0.0028)." },
        ],
        verdict: "fail",
        gate: "Contract violation plus golden regression. You shipped nothing — the model moved under you.",
      },
      prompt: {
        checks: [
          { name: "contract", kind: "contract", status: "pass", detail: "All rows valid JSON; severity in range." },
          { name: "golden", kind: "golden", status: "fail", detail: "4 / 20 changed. e.g. “minor delay” low → medium." },
          { name: "distribution", kind: "dist", status: "warn", detail: "Severity mix shifted lower-to-mid.", bars: { before: [55, 35, 10], after: [41, 47, 12], labels: ["low", "med", "high"] } },
          { name: "budget", kind: "budget", status: "pass", detail: "≈ unchanged at $0.0021 / row." },
        ],
        verdict: "fail",
        gate: "Golden regression over threshold (1 flip allowed, 4 observed). The reword changed behaviour you didn’t intend.",
      },
      upstream: {
        checks: [
          { name: "contract", kind: "contract", status: "pass", detail: "Outputs still well-formed and in range." },
          { name: "golden", kind: "golden", status: "pass", detail: "Labeled cases unchanged and still correct." },
          { name: "distribution", kind: "dist", status: "fail", detail: "“unknown / other” jumped 3% → 22%. The classifier is meeting alert types it was never built for.", bars: { before: [97, 3], after: [78, 22], labels: ["known", "other"] } },
          { name: "budget", kind: "budget", status: "pass", detail: "Within budget." },
        ],
        verdict: "fail",
        gate: "Distribution alarm. Nothing in the repo moved — the inputs did. A golden-set-only test never sees this one.",
      },
    },
  },
  tickets: {
    label: "Support ticket triage",
    column: "priority",
    allowed: "P0 · P1 · P2 · P3",
    goldenN: 30,
    branch: "feat/triage-prompt-v3",
    example: "“Can’t log in since the update, losing customers by the hour”",
    changes: {
      model: {
        checks: [
          { name: "contract", kind: "contract", status: "fail", detail: "1 row returned priority “urgent” — not one of P0–P3." },
          { name: "golden", kind: "golden", status: "fail", detail: "5 / 30 labeled tickets changed priority." },
          { name: "distribution", kind: "dist", status: "warn", detail: "Inflation toward higher priority.", bars: { before: [22, 48, 30], after: [31, 44, 25], labels: ["P0/P1", "P2", "P3"] } },
          { name: "budget", kind: "budget", status: "warn", detail: "+28% cost / row on the new snapshot." },
        ],
        verdict: "fail",
        gate: "Contract plus golden regression — and priority is inflating, which floods your on-call queue. No deploy on your side.",
      },
      prompt: {
        checks: [
          { name: "contract", kind: "contract", status: "pass", detail: "All rows valid; priority in range." },
          { name: "golden", kind: "golden", status: "fail", detail: "6 / 30 changed — “billing” tickets drifting into “account”." },
          { name: "distribution", kind: "dist", status: "warn", detail: "Category mix moved past threshold.", bars: { before: [22, 48, 30], after: [26, 46, 28], labels: ["P0/P1", "P2", "P3"] } },
          { name: "budget", kind: "budget", status: "pass", detail: "≈ unchanged." },
        ],
        verdict: "fail",
        gate: "Golden regression over threshold. The prompt tweak quietly re-routed a class of tickets.",
      },
      upstream: {
        checks: [
          { name: "contract", kind: "contract", status: "pass", detail: "Outputs well-formed." },
          { name: "golden", kind: "golden", status: "pass", detail: "Labeled tickets unchanged and correct." },
          { name: "distribution", kind: "dist", status: "fail", detail: "“unknown category” 4% → 19% after a new product line launched — tickets the classifier has never seen.", bars: { before: [96, 4], after: [81, 19], labels: ["known", "unknown"] } },
          { name: "budget", kind: "budget", status: "pass", detail: "Within budget." },
        ],
        verdict: "fail",
        gate: "Distribution alarm from an input shift, not a code change. Exactly the failure that slips past unit tests and only shows up in production days later.",
      },
    },
  },
  biomed: {
    label: "Biomedical evidence extraction",
    column: "extracted assertions",
    allowed: "entities must resolve to HGNC / RRID / Cellosaurus",
    goldenN: 50,
    branch: "feat/extraction-model-v4",
    example: "“anti-TH antibody (Millipore AB1542) labeled dopaminergic neurons in mouse midbrain”",
    changes: {
      model: {
        checks: [
          { name: "contract", kind: "contract", status: "fail", detail: "Extracted gene “TH1” doesn’t resolve to an HGNC symbol; one antibody carries no valid RRID. Ungrounded entities would enter the graph." },
          { name: "golden", kind: "golden", status: "fail", detail: "Relation precision fell on 4 / 50 expert-curated papers." },
          { name: "hallucination", kind: "dist", status: "fail", detail: "Hallucination rate 0.6% → 1.4% — over the <1% bar. Assertions with no grounding span in the source." },
          { name: "budget", kind: "budget", status: "warn", detail: "+22% cost / paper at thousands-of-papers-per-day throughput." },
        ],
        verdict: "fail",
        gate: "The hallucination bar broke and entities stopped resolving to controlled vocabularies — with nothing changed on your side. A model snapshot moved underneath the pipeline.",
      },
      prompt: {
        checks: [
          { name: "contract", kind: "contract", status: "pass", detail: "Entities resolve; every assertion grounded in a source span." },
          { name: "golden", kind: "golden", status: "fail", detail: "Recall dropped on 6 / 50 gold papers — the reword made extraction more conservative." },
          { name: "completeness", kind: "dist", status: "fail", detail: "Completeness 93% → 84% — under the >90% target. Roughly 1 in 7 experiments per paper now missed.", bars: { before: [93, 7], after: [84, 16], labels: ["extracted", "missed"] } },
          { name: "budget", kind: "budget", status: "pass", detail: "≈ unchanged." },
        ],
        verdict: "fail",
        gate: "Completeness fell under the 90% target. The prompt edit quietly traded recall for caution — invisible unless yield is measured against a baseline.",
      },
      upstream: {
        checks: [
          { name: "contract", kind: "contract", status: "pass", detail: "Outputs well-formed; entities resolve." },
          { name: "golden", kind: "golden", status: "pass", detail: "Gold papers unchanged and still extracted correctly." },
          { name: "unmapped", kind: "dist", status: "fail", detail: "Unmapped-entity rate 2% → 17% after a new assay modality appeared in the corpus — entity types neither the model nor the ontology has seen.", bars: { before: [98, 2], after: [83, 17], labels: ["resolved", "unmapped"] } },
          { name: "budget", kind: "budget", status: "pass", detail: "Within budget." },
        ],
        verdict: "fail",
        gate: "A new class of papers arrived and extraction silently degraded on them. The gold set didn’t move, so a golden-only check stays green while real-world coverage rots.",
      },
    },
  },
};

function DriftChart() {
  const W = 340, H = 132, padL = 26, padR = 10, padT = 10, padB = 20, maxY = 25;
  const n = driftSeries.length;
  const x = (i) => padL + (i / (n - 1)) * (W - padL - padR);
  const y = (v) => padT + (1 - v / maxY) * (H - padT - padB);
  const baseAvg = driftSeries.slice(0, BUMP).reduce((a, b) => a + b, 0) / BUMP;
  const line = driftSeries.map((v, i) => `${i === 0 ? "M" : "L"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ");
  const area = `${line} L${x(n - 1).toFixed(1)},${(H - padB).toFixed(1)} L${x(0).toFixed(1)},${(H - padB).toFixed(1)} Z`;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} style={{ width: "100%", height: "auto", display: "block" }} role="img" aria-label="Percent of alerts classified high severity over 30 days, rising after a model snapshot on day 18.">
      {[0, 12.5, 25].map((t) => (
        <g key={t}>
          <line x1={padL} x2={W - padR} y1={y(t)} y2={y(t)} stroke={c.border} strokeWidth="1" />
          <text x={padL - 5} y={y(t) + 3} textAnchor="end" fill={c.faint} style={{ fontFamily: mono, fontSize: 8 }}>{t}%</text>
        </g>
      ))}
      <line x1={padL} x2={W - padR} y1={y(baseAvg)} y2={y(baseAvg)} stroke={c.faint} strokeWidth="1" strokeDasharray="3 3" />
      <text x={W - padR} y={y(baseAvg) - 4} textAnchor="end" fill={c.faint} style={{ fontFamily: mono, fontSize: 8 }}>baseline ≈ {baseAvg.toFixed(0)}%</text>
      <defs>
        <linearGradient id="g" x1="0" x2="0" y1="0" y2="1">
          <stop offset="0%" stopColor={c.signal} stopOpacity="0.32" />
          <stop offset="100%" stopColor={c.signal} stopOpacity="0" />
        </linearGradient>
      </defs>
      <path d={area} fill="url(#g)" />
      <path d={line} fill="none" stroke={c.signal} strokeWidth="2" />
      <line x1={x(BUMP)} x2={x(BUMP)} y1={padT} y2={H - padB} stroke={c.fail} strokeWidth="1" strokeDasharray="2 3" />
      <circle cx={x(BUMP)} cy={y(driftSeries[BUMP])} r="3" fill={c.fail} />
      <text x={x(BUMP) - 4} y={padT + 8} textAnchor="end" fill={c.fail} style={{ fontFamily: mono, fontSize: 8 }}>model snapshot</text>
    </svg>
  );
}

function DistBars({ bars }) {
  const rows = bars.labels.map((l, i) => ({ l, before: bars.before[i], after: bars.after[i] }));
  return (
    <div className="mt-3 flex flex-col gap-1.5">
      {rows.map((r) => (
        <div key={r.l} className="flex items-center gap-2">
          <span style={{ color: c.faint, fontFamily: mono, fontSize: 10, width: 46 }}>{r.l}</span>
          <div className="flex-1 flex flex-col gap-1">
            <div className="h-1.5 rounded-full" style={{ background: "#262A33" }}>
              <div className="h-1.5 rounded-full" style={{ width: `${r.before}%`, background: c.faint }} />
            </div>
            <div className="h-1.5 rounded-full" style={{ background: "#262A33" }}>
              <div className="h-1.5 rounded-full" style={{ width: `${r.after}%`, background: c.signal }} />
            </div>
          </div>
          <span style={{ color: c.faint, fontFamily: mono, fontSize: 10, width: 62 }}>{r.before}→{r.after}%</span>
        </div>
      ))}
      <div className="flex gap-3 mt-0.5" style={{ fontFamily: mono, fontSize: 9, color: c.faint }}>
        <span className="flex items-center gap-1"><span className="inline-block h-1.5 w-3 rounded-full" style={{ background: c.faint }} />baseline</span>
        <span className="flex items-center gap-1"><span className="inline-block h-1.5 w-3 rounded-full" style={{ background: c.signal }} />this run</span>
      </div>
    </div>
  );
}

export default function App() {
  const [domain, setDomain] = useState("gtfs");
  const [change, setChange] = useState("model");
  const [entered, setEntered] = useState(false);
  const reduce = typeof window !== "undefined" && window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  useEffect(() => {
    setEntered(false);
    const id = setTimeout(() => setEntered(true), 20);
    return () => clearTimeout(id);
  }, [domain, change]);

  const d = domains[domain];
  const sc = d.changes[change];
  const CM = changeMeta[change];
  const delay = (i) => (reduce ? 0 : i * 110);

  return (
    <div style={{ background: c.bg, color: c.text, fontFamily: sans, minHeight: "100%" }}>
      {/* hero */}
      <div style={{ background: "radial-gradient(120% 80% at 80% 0%, rgba(136,147,242,0.12), rgba(20,22,27,0) 60%)" }}>
        <div className="mx-auto max-w-xl px-4 pt-8 pb-2">
          <div style={{ fontFamily: mono, fontSize: 11, letterSpacing: "0.18em", color: c.signal, textTransform: "uppercase" }}>
            assay · a merge-time gate for LLM columns
          </div>
          <h1 className="mt-3" style={{ fontSize: 29, lineHeight: 1.1, fontWeight: 700, letterSpacing: "-0.025em" }}>
            The change passed every test you have. It still broke your data.
          </h1>
          <p className="mt-3" style={{ color: c.muted, fontSize: 14.5, lineHeight: 1.6 }}>
            QuantumLane classifies live TTC service alerts with one LLM call —{" "}
            <span style={{ fontFamily: mono, color: c.signal, fontSize: 13 }}>classify_alert</span> writes{" "}
            <span style={{ fontFamily: mono, fontSize: 13 }}>cause · severity · affected_routes</span>. Those columns feed a dashboard. Here is the failure that has no error message.
          </p>
        </div>
      </div>

      <div className="mx-auto max-w-xl px-4 pb-8 flex flex-col gap-7">
        {/* Act 1 — the silent failure */}
        <div className="mt-3 grid grid-cols-1 gap-3">
          <div className="rounded-xl p-4" style={{ background: c.panel, border: `1px solid ${c.border}` }}>
            <div style={{ fontSize: 12.5, fontWeight: 600, color: c.muted }}>What every check you own reported</div>
            <div className="mt-3 flex flex-col gap-2">
              {["CI pipeline — green", "No exceptions thrown", "Schema unchanged", "Uptime monitor — green"].map((t) => (
                <div key={t} className="flex items-center gap-2" style={{ fontSize: 13 }}>
                  <span className="inline-flex items-center justify-center rounded-full" style={{ width: 18, height: 18, background: c.pass + "22", color: c.pass }}><Check size={12} /></span>
                  {t}
                </div>
              ))}
            </div>
            <div className="mt-3" style={{ fontFamily: mono, fontSize: 11, color: c.faint }}>everything looked fine.</div>
          </div>

          <div className="rounded-xl p-4" style={{ background: c.panel, border: `1px solid ${c.fail}44` }}>
            <div style={{ fontSize: 12.5, fontWeight: 600, color: c.muted }}>What the data actually did</div>
            <div className="mt-3"><DriftChart /></div>
            <div className="mt-2" style={{ fontSize: 12.5, color: c.text, lineHeight: 1.55 }}>
              A model snapshot shifted on day 18. “High severity” crept from ~10% to ~17% — so ops chased <span style={{ color: c.fail, fontWeight: 600 }}>~40% more high-priority alerts</span>, most of them phantom. No error fired. No page was sent. You found out from a confused operator.
            </div>
          </div>
        </div>

        <div style={{ borderTop: `1px solid ${c.border}` }} />

        {/* Act 2 — the gate (hero) */}
        <div>
          <div style={{ fontFamily: mono, fontSize: 11, letterSpacing: "0.16em", color: c.signal, textTransform: "uppercase" }}>the fix</div>
          <h2 className="mt-2" style={{ fontSize: 21, fontWeight: 700, letterSpacing: "-0.02em" }}>The same change, caught at the door</h2>
          <p className="mt-2" style={{ color: c.muted, fontSize: 13.5, lineHeight: 1.55 }}>
            A declarative gate runs in CI whenever a prompt, model, or upstream feed changes — the same shape whether the column holds a transit-alert severity or an assertion extracted from a biomedical paper. Pick a domain and what changed; watch it block the merge.
          </p>

          {/* domain tabs */}
          <div className="mt-4 flex flex-col gap-2">
            {Object.entries(domains).map(([k, dm]) => {
              const active = domain === k;
              return (
                <button key={k} onClick={() => setDomain(k)} className="rounded-lg px-3 py-2.5 transition-all text-left" style={{ background: active ? "rgba(136,147,242,0.12)" : c.panel, border: `1px solid ${active ? c.signal : c.border}`, color: active ? c.signal : c.muted, cursor: "pointer" }}>
                  <div style={{ fontSize: 13.5, fontWeight: 600 }}>{dm.label}</div>
                  <div style={{ fontFamily: mono, fontSize: 10, color: active ? c.signal : c.faint, marginTop: 2 }}>guards {dm.column}</div>
                </button>
              );
            })}
          </div>

          {/* change chips */}
          <div className="mt-2 flex gap-2 flex-wrap">
            {Object.entries(changeMeta).map(([k, m]) => {
              const Icon = m.icon;
              const active = change === k;
              return (
                <button key={k} onClick={() => setChange(k)} className="rounded-lg px-3 py-2 transition-all flex items-center gap-1.5" style={{ background: active ? "rgba(136,147,242,0.12)" : c.code, border: `1px solid ${active ? c.signal : c.border}`, color: active ? c.signal : c.muted, cursor: "pointer", fontSize: 12.5, fontWeight: 600 }}>
                  <Icon size={13} />
                  {m.label}
                </button>
              );
            })}
          </div>

          {/* PR check panel */}
          <div className="mt-4 rounded-xl overflow-hidden" style={{ border: `1px solid ${c.border}`, background: c.code }}>
            {/* PR header */}
            <div className="px-4 py-3 flex items-center gap-2" style={{ borderBottom: `1px solid ${c.border}`, background: c.panel }}>
              <GitPullRequest size={15} style={{ color: c.fail }} />
              <span style={{ fontFamily: mono, fontSize: 12, color: c.text }}>{d.branch}</span>
              <span className="ml-auto" style={{ fontFamily: mono, fontSize: 10, color: c.faint }}>{CM.note}</span>
            </div>

            {/* check rows */}
            <div className="px-4 py-3 flex flex-col gap-2">
              <div style={{ fontFamily: mono, fontSize: 11, color: c.muted }} className="mb-1">
                assay / column-guard ({d.column})
              </div>
              {sc.checks.map((ch, i) => (
                <div key={ch.name} className="rounded-lg px-3 py-2.5" style={{ background: c.panel, border: `1px solid ${c.border}`, opacity: entered ? 1 : 0, transform: entered ? "translateY(0)" : "translateY(8px)", transition: "opacity .38s ease, transform .38s ease", transitionDelay: `${delay(i)}ms` }}>
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2 min-w-0">
                      <span className="inline-flex items-center justify-center rounded-full flex-shrink-0" style={{ width: 20, height: 20, background: sColor[ch.status] + "22", color: sColor[ch.status] }}><SIcon s={ch.status} /></span>
                      <span style={{ fontFamily: mono, fontSize: 12.5, fontWeight: 600 }}>{ch.name}</span>
                    </div>
                    <span style={{ fontFamily: mono, fontSize: 9, color: ch.kind === "dist" ? c.signal : c.faint, border: `1px solid ${ch.kind === "dist" ? "rgba(136,147,242,0.4)" : c.border}`, borderRadius: 4, padding: "1px 6px", flexShrink: 0 }}>{kindLabel[ch.kind]}</span>
                  </div>
                  <div style={{ color: c.muted, fontSize: 12.5, lineHeight: 1.5, marginTop: 6 }}>{ch.detail}</div>
                  {ch.bars && <DistBars bars={ch.bars} />}
                </div>
              ))}
            </div>

            {/* bot verdict */}
            <div className="px-4 pb-4">
              <div className="rounded-lg p-3" style={{ background: c.code, border: `1px solid ${sColor[sc.verdict]}66`, opacity: entered ? 1 : 0, transform: entered ? "translateY(0)" : "translateY(8px)", transition: "opacity .42s ease, transform .42s ease", transitionDelay: `${delay(sc.checks.length) + 70}ms` }}>
                <div className="flex items-center gap-2">
                  <span className="inline-flex items-center gap-1.5 rounded px-2 py-1" style={{ background: c.fail, color: c.bg, fontFamily: mono, fontSize: 11.5, fontWeight: 700, letterSpacing: "0.06em" }}><X size={12} /> CHECKS FAILED</span>
                  <span style={{ fontFamily: mono, fontSize: 10.5, color: c.faint }}><span className="inline-flex items-center gap-1"><Terminal size={10} /> assay test · exit 1</span></span>
                </div>
                <div style={{ color: c.text, fontSize: 13, lineHeight: 1.55, marginTop: 8 }}>{sc.gate}</div>
              </div>
              <div className="mt-3 flex items-center gap-2 rounded-lg px-3 py-2.5" style={{ background: "rgba(226,111,102,0.08)", border: `1px solid ${c.fail}55` }}>
                <Ban size={15} style={{ color: c.fail }} />
                <span style={{ fontSize: 12.5, color: c.text, fontWeight: 600 }}>Merge blocked</span>
                <span style={{ fontSize: 11.5, color: c.faint }} className="ml-auto">required check did not pass</span>
              </div>
            </div>
          </div>
        </div>

        <div style={{ borderTop: `1px solid ${c.border}` }} />

        {/* Act 3 — generality + positioning */}
        <div>
          <h2 style={{ fontSize: 17, fontWeight: 650, letterSpacing: "-0.01em" }}>One gate, any LLM-written column</h2>
          <p className="mt-2" style={{ color: c.muted, fontSize: 13.5, lineHeight: 1.55 }}>
            Transit alerts and support tickets are just two columns. The same four families of check guard any of these:
          </p>
          <div className="mt-3 grid grid-cols-1 gap-2">
            {[
              ["Extracted invoice totals", "amount must parse as currency; no hallucinated line items"],
              ["PII-redaction labels", "confidence distribution can’t silently sag below threshold"],
              ["Product-review sentiment", "score mix drifts when the model is bumped"],
              ["Entity / company extraction", "extracted IDs must satisfy referential checks"],
            ].map(([t, s]) => (
              <div key={t} className="rounded-lg px-3 py-2.5 flex items-start gap-2.5" style={{ background: c.panel, border: `1px solid ${c.border}` }}>
                <Zap size={13} style={{ color: c.signal, marginTop: 3, flexShrink: 0 }} />
                <div>
                  <div style={{ fontSize: 13, fontWeight: 600 }}>{t}</div>
                  <div style={{ color: c.faint, fontSize: 12, lineHeight: 1.45, marginTop: 1 }}>{s}</div>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* positioning line */}
        <div className="rounded-xl p-4" style={{ background: c.panel, border: `1px solid ${c.border}` }}>
          <div className="flex items-stretch gap-2 text-center" style={{ fontFamily: mono, fontSize: 11 }}>
            <div className="flex-1 rounded-lg px-2 py-3" style={{ background: c.code, border: `1px solid ${c.border}`, color: c.faint }}>
              unit tests<br /><span style={{ color: c.fail }}>too blind</span>
            </div>
            <div className="flex-1 rounded-lg px-2 py-3" style={{ background: "rgba(136,147,242,0.10)", border: `1px solid ${c.signal}`, color: c.signal }}>
              assay gate<br /><span style={{ fontWeight: 700 }}>merge time</span>
            </div>
            <div className="flex-1 rounded-lg px-2 py-3" style={{ background: c.code, border: `1px solid ${c.border}`, color: c.faint }}>
              observability<br /><span style={{ color: c.fail }}>too late</span>
            </div>
          </div>
          <p className="mt-3" style={{ color: c.muted, fontSize: 12.5, lineHeight: 1.55, textAlign: "center" }}>
            Unit tests can’t see statistical drift. Observability sees it in production, after the damage. The gate runs assertions the moment something changes — and catches the input shift that neither of the others can.
          </p>
        </div>

        <div style={{ color: c.faint, fontSize: 11, lineHeight: 1.6, textAlign: "center", fontFamily: mono }}>
          demo · illustrative figures, not real measurements · “assay” is a placeholder name
        </div>
      </div>
    </div>
  );
}
