import { useState } from "react";
import { ArrowRight, Info } from "lucide-react";
import { Button as B } from "../components/ui/button";
import {
  api,
  Badge,
  mode,
  money,
  Policy,
  rules,
  Run,
  statuses,
} from "./shared";
import data from "../../benchmarks/standard-gemini-v1-v2.json";
const c = data.comparison,
  manifest = data.configs[0].config.manifest;
const pct = (v: number) => (100 * v).toFixed(1) + "%";
const focus: Record<string, string> = {
  "liability-08": "Insurance vs. liability cap",
  "law-08": "Court venue vs. governing law",
  "renewal-05": "Safeguard · inferred consent",
  "liability-05": "Safeguard · liability exclusion",
};
type Case = (typeof c.cases)[number];
function example(id: string) {
  return manifest.find((m) => m.id === id)!;
}
function raw(row: Case["after"]) {
  return (row.model_output as Record<string, { value: string }> | null)?.[
    row.rule
  ]?.value?.replaceAll("_", " ");
}
function Comparison({ item }: { item: Case }) {
  const m = example(item.id);
  return (
    <div>
      <blockquote>{m.passages.join(" ")}</blockquote>
      <div className="pair">
        {[item.before, item.after].map((r, i) => (
          <div className="box" key={i}>
            <b>
              v{i + 1} · {raw(r) || "Rule calculation"}
            </b>
            {r.model_match === false &&
              r.passed &&
              r.method === "deterministic" && (
                <p className="warning">
                  Raw interpretation missed the proposed label. A policy
                  safeguard caught it.
                </p>
              )}
            <div>
              <Badge s={r.prediction} />
            </div>
            <small>
              {r.method} · {r.exact ? "Quote verified" : "No verified quote"}
            </small>
            <p>{r.evidence.join(" ")}</p>
            <small>
              {r.latency_ms ?? "—"} ms · {money(r.estimated_micro_usd)}
            </small>
          </div>
        ))}
      </div>
      <p>
        Proposed label · {statuses[m.expected_status]} — {m.explanation}
      </p>
    </div>
  );
}
export function Evaluations() {
  const [filter, set] = useState("All");
  const a = c.summaries[0],
    b = c.summaries[1];
  const outcomes: Record<string, string> = {
    Improved: "improvement",
    Regressed: "regression",
    Unchanged: "unchanged",
  };
  const matches = (r: Case, k: string) =>
    k === "All" || r.outcome.startsWith(outcomes[k]);
  const rows = c.cases
    .filter((r) => matches(r, filter))
    .sort((x, y) => Number(!!focus[y.id]) - Number(!!focus[x.id]));
  return (
    <>
      <p>
        {c.variants[0].model} · {a.pipeline.cases} held-out cases ·{" "}
        {a.deterministic_policy.cases} deterministic · {a.model_cases} model
        interpretations
      </p>
      <div className="warning">
        <Info />
        Provisional · Synthetic cases pending human verification
      </div>
      <div className="pair">
        {["Pipeline accuracy", "Raw model accuracy"].map((label, j) => (
          <div className="panel" key={label}>
            <h3>{label}</h3>
            {[a, b].map((r, i) => {
              const value = j
                ? r.raw_model_fact_accuracy
                : r.pipeline.classification_accuracy;
              return (
                <div className="row metric" key={i}>
                  v{i + 1}
                  <div className="track">
                    <div
                      style={{
                        width: pct(value),
                        background: i ? "#702d35" : "#98948b",
                      }}
                    />
                  </div>
                  <b>{pct(value)}</b>
                </div>
              );
            })}
            <small>
              {j
                ? "Before policy checks · " + a.model_cases + " model cases"
                : "After policy checks · all " + a.pipeline.cases + " cases"}
            </small>
          </div>
        ))}
      </div>
      <details className="panel">
        <summary>Metrics, usage and scoring</summary>
        <div className="metrics">
          <b>Metric</b>
          <b>v1</b>
          <b>v2</b>
        </div>
        {[
          "Precision",
          "Recall",
          "F1",
          "Citation match",
          "Valid outputs",
          "Mean latency",
          "p95 latency",
          "Tokens in / out",
          "Estimated cost",
        ].map((name, i) => (
          <div className="metrics" key={name}>
            <span>{name}</span>
            {[a, b].map((s, j) => (
              <b key={j}>
                {
                  [
                    pct(s.pipeline.precision),
                    pct(s.pipeline.recall),
                    pct(s.pipeline.f1),
                    pct(s.pipeline.citation_match_rate),
                    pct(s.structured_output_validity),
                    Math.round(s.mean_inference_ms) + " ms",
                    s.p95_inference_ms + " ms",
                    s.input_tokens_known + " / " + s.output_tokens_known,
                    money(s.known_micro_usd),
                  ][i]
                }
              </b>
            ))}
          </div>
        ))}
        <p>
          Accuracy counts exact classifications across all {a.pipeline.cases}{" "}
          cases. F1 combines precision (correct alerts / all scored alerts) and
          recall (detected alerts / expected alerts). It excludes uncertain
          reference labels and scores only{" "}
          {a.pipeline.tp + a.pipeline.fp + a.pipeline.tn + a.pipeline.fn}{" "}
          definitive cases. Violations and missing required clauses count as
          alerts. Abstentions count as no alert.
        </p>
        <p>
          Citation match checks exact quotes in {a.pipeline.citation_cases}{" "}
          evidence-required cases. Semantic support is unrated. Usage, latency
          and schema validity cover {a.model_cases} Gemini requests per prompt.
        </p>
      </details>
      <h2>Case comparison</h2>
      <div className="row switches">
        {["All", "Improved", "Regressed", "Unchanged"].map((k) => (
          <button
            key={k}
            className={filter === k ? "active" : ""}
            onClick={() => set(k)}
          >
            {k} {c.cases.filter((r) => matches(r, k)).length}
          </button>
        ))}
      </div>
      {rows.map((r, i) => (
        <details className="case" key={filter + r.id} open={i === 0}>
          <summary>
            {focus[r.id] || r.id}{" "}
            <small>{r.outcome.replaceAll("_", " ")}</small>
          </summary>
          <Comparison item={r} />
        </details>
      ))}
      {!rows.length && <div className="panel">No cases in this category.</div>}
    </>
  );
}
export function Playground({
  books,
  live,
}: {
  books: Policy[];
  live: boolean;
}) {
  const [text, set] = useState(example("liability-08").passages[0]),
    [book, choose] = useState("standard"),
    [consent, agree] = useState(false),
    [runs, save] = useState<Run[]>([]),
    [busy, wait] = useState(false),
    [error, fail] = useState("");
  async function submit(pair: boolean) {
    wait(true);
    fail("");
    save([]);
    try {
      const result = await api("playground" + (pair ? "/compare" : ""), {
        clause: text,
        synthetic: true,
        external_consent: true,
        playbook: book,
      });
      save(
        pair
          ? result.results
          : [
              {
                ...result,
                findings: (await api("reviews/" + result.id + "/findings"))
                  .findings,
              },
            ],
      );
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  const sample = c.cases.find((x) => example(x.id).passages.join(" ") === text);
  function change(t: string) {
    agree(false);
    set(t);
    save([]);
    fail("");
  }
  return (
    <>
      <p>
        Test one fictional clause against a playbook. Never enter personal or
        confidential information.
      </p>
      <fieldset disabled={busy} className="panel">
        <div className="row switches">
          {Object.keys(focus)
            .slice(0, 3)
            .map((id) => (
              <button
                key={id}
                onClick={() => change(example(id).passages.join(" "))}
              >
                {rules[example(id).rule]}
              </button>
            ))}
        </div>
        <textarea
          aria-label="Synthetic clause"
          value={text}
          maxLength={600}
          onChange={(e) => change(e.target.value)}
        />
        <div className="row">
          <select
            aria-label="Playbook"
            value={book}
            onChange={(e) => {
              choose(e.target.value);
              save([]);
            }}
          >
            {books.map((b) => (
              <option value={b.name} key={b.name}>
                {b.name} playbook
              </option>
            ))}
          </select>
          <small>{Array.from(text).length} / 600</small>
        </div>
        <label className="consent">
          <input
            type="checkbox"
            checked={consent}
            onChange={(e) => agree(e.target.checked)}
          />
          I confirm this clause is fictional and consent to processing by Google
          Gemini when live inference is enabled.
        </label>
        <small>
          {live
            ? "Live Gemini enabled"
            : "Live inference disabled · Local rules only. Saved comparisons appear separately."}
        </small>
        <div className="actions">
          <B disabled={!consent || !text.trim()} onClick={() => submit(false)}>
            Analyze
          </B>
          <B
            variant="outline"
            disabled={!consent || !text.trim()}
            onClick={() => submit(true)}
          >
            Compare v1 vs v2 <ArrowRight />
          </B>
        </div>
      </fieldset>
      {busy && <p role="status">Checking the clause…</p>}
      {error && <p role="alert">{error}</p>}
      {runs.length === 2 && (
        <p>
          {runs.filter((r) => r.provenance.mode === "gemini").length !== 2
            ? "Live comparison unavailable. Showing each result independently. "
            : ""}
          {
            runs[0].findings.filter(
              (f, i) => f.status !== runs[1].findings[i].status,
            ).length
          }{" "}
          classification changes ·{" "}
          {
            runs[0].findings.filter(
              (f, i) =>
                JSON.stringify(f.evidence) !==
                JSON.stringify(runs[1].findings[i].evidence),
            ).length
          }{" "}
          evidence changes
        </p>
      )}
      <div className="pair">
        {runs.map((r) => (
          <div className="panel" key={r.id}>
            <h3>
              {r.provenance.prompt} · {mode(r)}
            </h3>
            <small>
              {r.provenance.error || ""} {r.provenance.latency_ms} ms ·{" "}
              {money(r.provenance.estimated_micro_usd)}
            </small>
            {r.findings.map((f) => (
              <details key={f.rule} open={!!f.evidence.length}>
                <summary>
                  {rules[f.rule]} <Badge s={f.status} />
                </summary>
                {f.explanation}
                {f.evidence.map((e) => (
                  <blockquote key={e.start}>{e.quote}</blockquote>
                ))}
              </details>
            ))}
          </div>
        ))}
      </div>
      {sample && book === "standard" && (
        <section className="panel">
          <h3>Saved Gemini comparison · {sample.id}</h3>
          <small>Provisional benchmark example · Standard policy</small>
          <Comparison item={sample} />
        </section>
      )}
    </>
  );
}

export function Research() {
  const row = c.cases.find((x) => x.id === "renewal-05")!;
  return (
    <section className="research">
      <div>
        <h2>Review benchmark</h2>
        <p>
          {c.variants[0].model} · {c.summaries[0].pipeline.cases} synthetic
          cases
          <br />
          Provisional labels awaiting human verification.
        </p>
        <a href="#Evaluations/saas">Inspect the cases ↗</a>
      </div>
      <div>
        <table>
          <thead>
            <tr>
              <th>Accuracy</th>
              <th>Prompt v1</th>
              <th>Prompt v2</th>
            </tr>
          </thead>
          <tbody>
            {["Raw interpretation", "Final pipeline"].map((label, i) => (
              <tr key={label}>
                <td>{label}</td>
                {c.summaries.map((r, j) => (
                  <td key={j}>
                    {pct(
                      i
                        ? r.pipeline.classification_accuracy
                        : r.raw_model_fact_accuracy,
                    )}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
        <p>
          Raw accuracy covers {c.summaries[0].model_cases} model cases. The
          pipeline also includes {c.summaries[0].deterministic_policy.cases}{" "}
          rule-based cases. In {row.id}, v2 read consent inferred from access
          logs as “{raw(row.after)}”. The policy engine flagged it for human
          review.
        </p>
      </div>
    </section>
  );
}
