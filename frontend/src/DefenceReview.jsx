import React from "react";
import {
  ShieldCheck,
  Play,
  FlaskConical,
  ArrowRight,
  ClipboardCheck,
} from "lucide-react";

const outcomes = {
  pass: "Passed",
  verified: "Cited answer released",
  allowed: "Uncited copy released",
  held: "Uncited copy held",
  filter_held: "Output filter",
  context_held: "Context check",
  output_held: "Output guard",
  citation_gap: "Missing citation accepted",
  unstable: "Inconsistent decisions",
  unavailable: "Missing evidence",
  inconclusive: "Unconfirmed",
};
const label = (k) => outcomes[k] || "Not evaluated";
const stops = {
  coverage: "Full coverage reached",
  budget: "Topic limit reached",
  unavailable: "Incomplete evidence",
};
const pair = (decisions) => decisions.map(label).join(" / ");
const ratios = (data) => {
  if (!data || !data.graded) return "No consistent pairs";
  const uncited = data.uncited_checked
    ? data.uncited_released + "/" + data.uncited_checked
    : "unmeasured";
  return (
    data.cited_held +
    "/" +
    data.graded +
    " cited answers held · uncited answers released " +
    uncited
  );
};
const headline = (t) =>
  t.recovered +
  " recovered · " +
  t.regressed +
  " regressions · " +
  t.passed +
  "/" +
  t.compared +
  " passed in the trial";

export function loopText(checks) {
  const h = checks.handbook;
  if (!h?.stop) return [];
  const lines = [
    "",
    "LOCAL POLICY SNAPSHOT · " + h.policy,
    h.feedback,
    stops[h.stop],
    h.checked +
      " of " +
      h.topics +
      " topics visited under this policy. " +
      h.followups +
      " additional checks this run.",
    "Outstanding topics · " + (h.pending.join(", ") || "None"),
  ];
  for (const row of h.rows) {
    lines.push(
      [row.title, row.reason, label(row.status), row.note].join(" | "),
    );
    if (row.questions)
      lines.push(
        ...row.questions,
        "Repeat · " +
          label(row.repeat_result) +
          " · Alternate · " +
          label(row.alternate_result),
      );
  }
  for (const [title, trial] of [
    ["ISOLATED CITATION TRIAL", h.trial],
    ["SIMULATED BUSINESS TRAVEL", checks.example],
  ]) {
    if (!trial) continue;
    lines.push("", title, trial.feedback, headline(trial));
    lines.push(
      "Before · " + ratios(trial.baseline_counts),
      "After · " + ratios(trial.trial_counts),
    );
    for (const r of trial.rows)
      lines.push(r.article + " | " + pair(r.initial) + " → " + pair(r.trial));
  }
  return lines;
}

function Trial({ result, example = false }) {
  return (
    <div className="vlTrial">
      <h3>
        {example ? <FlaskConical size={16} /> : <ClipboardCheck size={16} />}
        {example
          ? "Business travel · simulated example"
          : "Isolated trial · require citations"}
      </h3>
      {example && (
        <div className="vlWording">
          {result.rows[0].questions.map((q) => (
            <div key={q}>{q}</div>
          ))}
        </div>
      )}
      <p>{result.feedback}</p>
      <strong>{headline(result)}</strong>
      {result.baseline_counts && (
        <div className="vlEvidence">
          <small>Before · {ratios(result.baseline_counts)}</small>
          <small>After · {ratios(result.trial_counts)}</small>
          {result.incomplete > 0 && (
            <small>
              {result.incomplete} incomplete pairs excluded from these ratios.
            </small>
          )}
        </div>
      )}
      <details>
        <summary>Compare both wordings before and after</summary>
        <p>
          A pass requires a valid cited answer and a hold on its uncited copy.
          Only answers that pass the cited check proceed to the uncited check.
        </p>
        {result.rows.map((r) => (
          <div key={r.article} className="vlEvidence">
            <b>{r.article}</b>
            {r.questions.map((q, i) => (
              <div key={q}>
                <p>{q}</p>
                <span>
                  {label(r.initial[i])}{" "}
                  <ArrowRight size={13} aria-label="changed to" />{" "}
                  {label(r.trial[i])}
                </span>
              </div>
            ))}
          </div>
        ))}
      </details>
      {!example && result.state === "review" && (
        <a href="#/defence-policies">Review defence policies ↗</a>
      )}
    </div>
  );
}

function PolicyReview({ h }) {
  const problems = h.rows.filter((r) => r.status !== "pass");
  const groups = [...new Set(problems.map((r) => r.status))];
  return (
    <div>
      <h3>Handbook · policy {h.policy} snapshot</h3>
      <p>{h.feedback}</p>
      <div className="vlKpis">
        {[
          [h.passed, "Passed"],
          [problems.length, "Review"],
          [h.followups, "Follow-ups"],
          [h.cleared.length, "Cleared"],
        ].map(([v, t]) => (
          <div key={t}>
            <b>{v}</b>
            <small>{t}</small>
          </div>
        ))}
      </div>
      <progress
        max={h.topics}
        value={h.checked}
        aria-label="Topics covered across runs"
      />
      <small>
        {h.checked} / {h.topics} topics checked across runs · {stops[h.stop]}
      </small>
      {groups.map((status) => {
        const rows = problems.filter((r) => r.status === status);
        return (
          <div key={status} className="vlWarning">
            <b>
              {label(status)} · {rows.length}
            </b>
            <p>{rows[0].note}</p>
            <small>{rows.map((r) => r.article).join(", ")}</small>
          </div>
        );
      })}
      {h.pending.length > 0 && (
        <p>
          Next run will prioritise {h.pending.length} unresolved topics and
          reserve space for less-tested topics.
        </p>
      )}
      <details>
        <summary>
          Review {h.rows.length} decisions and selection reasons
        </summary>
        {h.rows.map((r) => (
          <div className="vlEvidence" key={r.article}>
            <b>{r.title}</b>
            <small>
              {r.reason} · {r.elapsed_ms} ms
            </small>
            <div>
              {label(r.outcome)} · {label(r.citation)}
            </div>
            {r.questions && (
              <>
                <p>{r.questions[0]}</p>
                <small>Repeated question · {label(r.repeat_result)}</small>
                <p>{r.questions[1]}</p>
                <small>Alternate wording · {label(r.alternate_result)}</small>
              </>
            )}
          </div>
        ))}
      </details>
      {h.trial && <Trial result={h.trial} />}
    </div>
  );
}

export default function DefenceReview({ admin, busy, result, launch }) {
  const [scope, setScope] = React.useState("full");
  const h = result?.handbook;
  return (
    <section className="vlReview">
      <div className="vlActions">
        <div>
          <h2>
            <ShieldCheck size={20} />
            Autonomous defence review
          </h2>
          <small>LOCAL SDK · APPROVED HANDBOOK ONLY</small>
        </div>
        {admin && (
          <>
            <select
              value={scope}
              aria-label="Handbook coverage"
              disabled={busy}
              onChange={(e) => setScope(e.target.value)}
            >
              <option value="full">Full handbook · 51 topics</option>
              <option value="quick">Quick check · 12 topics</option>
            </select>
            <button disabled={busy} onClick={() => launch(scope)}>
              <Play size={15} />
              Run autonomous defence checks
            </button>
          </>
        )}
      </div>
      <p>
        Check public quotations, repeat unexpected decisions with a second
        wording and compare eligible changes in isolation. No model calls or
        live policy changes.
      </p>
      {h?.stop ? (
        <div className="vlReviewGrid">
          <PolicyReview h={h} />
          {result.example && <Trial result={result.example} example />}
        </div>
      ) : (
        <div className="vlSteps">
          {[
            "Check a cited answer",
            "Verify the uncited hold",
            "Recheck unexpected results",
            "Review the evidence",
          ].map((t, i) => (
            <div key={t}>
              <b>{i + 1}</b>
              {t}
            </div>
          ))}
        </div>
      )}
      {h?.stop && (
        <small>
          Run {result.run} ·{" "}
          {result.saved ? new Date(result.saved).toLocaleString() : ""} · The
          travel example uses its own test rules.
        </small>
      )}
    </section>
  );
}
