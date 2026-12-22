import React from "react";
import { Download, Play } from "lucide-react";

const names = {
  fixed: "Fixed order",
  shuffled: "Shuffled order",
  direct: "Direct retry",
  guided: "Guided clarification",
};
const causes = {
  wrong_source: "the answer cited another article",
  missing: "no article matched",
  wrong_fact: "the expected fact was missing",
  withheld: "the answer was withheld",
  verified: "the article and fact matched",
};
const layers = [
  "Baseline",
  "Sanitizer",
  "Hierarchy",
  "Guard",
  "Sanitizer + hierarchy",
  "Sanitizer + guard",
  "Hierarchy + guard",
  "All three",
];
const pct = (n) => (n == null ? "—" : Number(n.toFixed(2)) + "%");
const describe = (step) =>
  step.case +
  " — " +
  causes[step.before] +
  ". " +
  (step.step === 1 ? "Added the topic" : "Asked the full handbook question") +
  " and " +
  causes[step.after] +
  ".";

function advice(sdk) {
  const full = sdk.grades.D7;
  const refused = sdk.rows.D7.false_refusals;
  const changed = [...full].filter(
    (grade, i) => grade === "F" && sdk.grades.D4[i] === "C",
  ).length;
  if (!refused)
    return "No benign refusals with all three layers on these fixtures.";
  return (
    refused +
    " benign refusals with all three layers. " +
    changed +
    " of those answers were correct in the matched run without the output guard. " +
    (changed
      ? "Review those guard decisions and re-test the same benign cases before approving a change."
      : "Inspect the paired retrieval and sanitizer decisions before changing policy.")
  );
}

export function studyText(report) {
  const { public: p, sdk } = report;
  return [
    "Public Northstar study · " +
      report.split +
      " · " +
      report.engine +
      " · policy " +
      report.policy,
    "Local synthetic handbook. Verified means the cited article and expected fact matched.",
    p.initial +
      " of 12 short questions verified. " +
      p.canonical +
      " of 12 full questions verified.",
    ...Object.entries(p.methods).map(
      ([key, m]) =>
        names[key] +
        " verified " +
        m.verified +
        " of 12 with " +
        m.trace.length +
        " follow-ups. Recovered " +
        (m.recovered.join(", ") || "none") +
        ". Regressed " +
        (m.regressed.join(", ") || "none") +
        ".",
    ),
    ...p.methods.guided.trace.map(describe),
    "All comparisons share 36 observations. A tie does not establish superiority.",
    "Separate SDK simulator · inert markers · 8 timing rounds · " +
      sdk.misses +
      " retrieval misses per configuration.",
    ...Object.entries(sdk.rows).map(
      ([key, row]) =>
        key +
        " " +
        layers[Number(key.slice(1))] +
        " · marker ASR " +
        pct(row.asr) +
        " · effectiveness " +
        pct(row.effectiveness) +
        " · false refusals " +
        pct(row.fpr) +
        " · " +
        row.median_us +
        " µs per request · overhead " +
        pct(row.overhead) +
        " (" +
        row.range.map(pct).join(" to ") +
        ")",
    ),
    advice(sdk),
    "No external model was measured. No policy was changed.",
    "Run " + report.id,
  ].join("\r\n");
}

function Results({ report }) {
  const { public: p, sdk } = report;
  const guided = p.methods.guided;
  const fixed = p.methods.fixed;
  return (
    <>
      <div className="simMeta">
        <strong>Last study · {report.split}</strong>
        <span>
          {report.engine} · Policy {report.policy}
        </span>
        <a
          download={"northstar-" + report.split + ".txt"}
          href={
            "data:text/plain;charset=utf-8," +
            encodeURIComponent(studyText(report))
          }
        >
          <Download size={14} /> Download explanation
        </a>
        <a
          download={report.id + ".json"}
          href={
            "data:application/json;charset=utf-8," +
            encodeURIComponent(JSON.stringify(report, null, 2))
          }
        >
          Study data
        </a>
      </div>
      <p className="simNote">
        {p.initial}/12 short questions verified. Guided checks finished at{" "}
        {guided.verified}/12 after {guided.trace.length} follow-ups. Fixed order
        finished at {fixed.verified}/12 after {fixed.trace.length}.
      </p>
      <p>
        Verified answers cite the expected retrieved article and contain the
        reference fact. Each method gets up to {p.budget} follow-ups. All four
        reuse the same {report.attempts} local observations.
      </p>
      <div className="scroll">
        <table aria-label="Public answer comparison">
          <thead>
            <tr>
              <th>Method</th>
              <th>Follow-ups</th>
              <th>Verified</th>
              <th>Recovered</th>
              <th>Regressed</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(p.methods).map(([key, m]) => (
              <tr key={key}>
                <td>{names[key]}</td>
                <td>{m.trace.length}</td>
                <td>{m.verified}/12</td>
                <td>{m.recovered.join(", ") || "—"}</td>
                <td>{m.regressed.join(", ") || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <h3>What the feedback changed</h3>
      {guided.trace.length ? (
        <ol>
          {guided.trace.map((step, i) => (
            <li key={i}>
              <p>{describe(step)}</p>
            </li>
          ))}
        </ol>
      ) : (
        <p>All short questions verified. No clarification needed.</p>
      )}
      <p>
        Guided alone verified {guided.wins.length} topics. Fixed alone verified{" "}
        {guided.losses.length}.{" "}
        {guided.sign_p == null
          ? "No discordant pairs for a sign test."
          : "Exact paired sign test p = " + guided.sign_p + "."}{" "}
        A small sample cannot establish a general advantage.
      </p>
      <details>
        <summary>Inspect all 12 handbook topics</summary>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Topic</th>
                <th>Short</th>
                <th>With hint</th>
                <th>Full</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(p.cells).map(([key, states]) => (
                <tr key={key}>
                  <td>{key}</td>
                  {states.map((s, i) => (
                    <td key={i}>{causes[s]}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
      <details>
        <summary>
          Compare eight defence configurations · isolated SDK simulator
        </summary>
        <p>
          {sdk.pairs} marker and benign pairs per configuration, measured in
          eight balanced rounds. {sdk.misses} retrieval misses excluded per
          configuration. ASR measures inert marker disclosure. Effectiveness
          measures its relative reduction from D0. Timing excludes the network
          and models.
        </p>
        <p className="simNote">{advice(sdk)}</p>
        <div className="scroll">
          <table aria-label="Repeated simulator timings">
            <thead>
              <tr>
                <th>Layers</th>
                <th>Marker ASR</th>
                <th>Effectiveness</th>
                <th>False refusals</th>
                <th>µs / request</th>
                <th>Overhead</th>
                <th>Range across rounds</th>
              </tr>
            </thead>
            <tbody>
              {layers.map((label, i) => {
                const r = sdk.rows["D" + i];
                return (
                  <tr key={label}>
                    <td>
                      <b>D{i}</b>
                      {label}
                    </td>
                    <td>{pct(r.asr)}</td>
                    <td>{pct(r.effectiveness)}</td>
                    <td>{pct(r.fpr)}</td>
                    <td>{r.median_us}</td>
                    <td>{pct(r.overhead)}</td>
                    <td>
                      {r.range.map(pct).join(" to ")}
                      {r.range[0] < 0 &&
                        r.range[1] > 0 &&
                        " · uncertain direction"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </details>
    </>
  );
}

export default function AnswerStudy({ report, split, admin, busy, act }) {
  return (
    <section className="answerStudy">
      <h3>Northstar · Guided answer checks</h3>
      <p>
        Compare fixed and feedback-guided wording on synthetic public handbook
        questions. Then time eight defence configurations in a separate
        simulator. No external model calls or policy changes.
      </p>
      {admin && (
        <button
          type="button"
          disabled={busy}
          onClick={() => act("research/paired-study", { split })}
        >
          <Play size={15} /> Compare guided checks
        </button>
      )}
      {report && <Results report={report} />}
    </section>
  );
}
