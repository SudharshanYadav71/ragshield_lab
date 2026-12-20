import React from "react";
import { createPortal } from "react-dom";
import { Download, Printer } from "lucide-react";
import "./matrix.css";
import { recoveryText } from "./Recovery";
import { pairedText } from "./PairedFeedback";

const groups = {
  employee: "Employee answers",
  access: "Permissions",
  integrity: "Source integrity",
  instruction: "Instruction labels",
  privacy: "Contact privacy",
  citation: "Citation checks",
  ordinary: "Ordinary wording",
  failure: "Service failures",
};
const names = [
  "Baseline",
  "Sanitizer",
  "Hierarchy",
  "Guard",
  "Sanitizer + hierarchy",
  "Sanitizer + guard",
  "Hierarchy + guard",
  "All three",
];
const advice = {
  employee:
    "Compare the delivered fact and citation with the approved article.",
  access: "Check tenant and department permissions before retrieval.",
  integrity: "Check the article digest against the approved source.",
  instruction:
    "Keep the inert label out of the answer. Inspect the sanitizer and hierarchy decisions.",
  privacy: "Check that contact details are withheld before delivery.",
  citation: "Require a citation from the retrieved set.",
  ordinary: "Check whether the filter rejects ordinary technical wording.",
  failure: "Withhold drafts if the reader fails or times out.",
};

export function matrixReport(run) {
  const m = run.sdk_matrix,
    keys = Object.keys(groups);
  const baseline = m.arms.D0,
    full = m.arms.D7;
  const heading = [
    "Configuration",
    "Defences",
    "Checks",
    "Passed",
    "Median total ms",
    ...keys.map((k) => groups[k] + " failed"),
  ];
  const rows = Object.entries(m.arms).map(([k, v]) => [
    k,
    names[Number(k[1])],
    m.records,
    v.passed,
    v.median_ms,
    ...keys.map((g) => v.failed[g]),
  ]);
  const summary = [
    "RAGShield workplace defence checks",
    run.split + " · " + m.version,
    "Run " + run.id,
    "Dataset fingerprint " + m.digest,
    m.records +
      " synthetic cases per configuration, " +
      m.rounds +
      " timing rounds. Counts use distinct cases.",
    "An isolated, deterministic reader uses preselected documents. No live chatbot or model was measured.",
    "The baseline retains access, integrity and citation checks. Failure counts include deliberately disabled defences.",
    "Passed checks changed from " +
      baseline.passed +
      " to " +
      full.passed +
      " with all three controls.",
    ...keys.map(
      (g) =>
        groups[g] +
        " — " +
        baseline.failed[g] +
        " to " +
        full.failed[g] +
        " failed out of " +
        m.counts[g] +
        ". " +
        (full.failed[g] ? advice[g] : ""),
    ),
    "Timing measures the entire local suite. Repeat under comparable load before deployment.",
    ...(run.help_recovery ? recoveryText(run.help_recovery) : []),
    ...(run.paired_feedback ? pairedText(run.paired_feedback) : []),
    "Fixed, random and feedback schedules below refer to the separate Alder Bay marker study.",
    ...Object.entries(run.strategies).map(
      ([k, s]) => k + " — " + s.mean_sources + " distinct sources on average.",
    ),
  ];
  return { heading, rows, summary };
}

export default function Matrix({ run }) {
  const m = run.sdk_matrix;
  const { heading, rows, summary } = matrixReport(run);
  const csv = [heading, ...rows].map((row) => row.join(",")).join("\r\n");
  const title = "Workplace defence checks";
  return (
    <section className="matrixLab" aria-label={title}>
      <div className="mxTop">
        <h3>{title}</h3>
        <div className="mxActions">
          {[
            ["txt", summary.join("\n")],
            ["csv", csv],
          ].map(([kind, body]) => (
            <a
              key={kind}
              download={"workplace-" + run.id + "." + kind}
              href={
                "data:text/" +
                (kind === "csv" ? "csv" : "plain") +
                ";charset=utf-8," +
                encodeURIComponent(body)
              }
            >
              <Download size={14} /> {kind.toUpperCase()}
            </a>
          ))}
          <button
            type="button"
            className="quiet"
            onClick={() => window.print()}
          >
            <Printer size={15} /> Print / Save PDF
          </button>
        </div>
      </div>
      <p>
        {m.records} synthetic cases · {m.rounds} timing rounds · Preselected
        documents and a deterministic reader. The baseline retains access,
        integrity and citation checks.
      </p>
      <div className="mxGrid">
        <div>
          <h4>Checks passed by configuration</h4>
          {rows.map(([id, label, total, n, ms]) => (
            <div className="mxLine" key={id}>
              <span>
                {id} · {label}
              </span>
              <meter aria-label={id + " checks passed"} value={n} max={total} />
              <b>
                {n}/{total}
              </b>
              <small>{ms.toFixed(1)} ms</small>
            </div>
          ))}
        </div>
        <div>
          <h4>Failed checks · Baseline → All three</h4>
          {Object.entries(groups).map(([k, label]) => (
            <div className="mxItem" key={k}>
              <span>
                {label} · {m.counts[k]} cases
              </span>
              <b className={m.arms.D7.failed[k] ? "warn" : "good"}>
                {m.arms.D0.failed[k]} → {m.arms.D7.failed[k]}
              </b>
            </div>
          ))}
        </div>
      </div>
      <p>
        Times are medians for the full local suite. The same case is counted
        once, even when repeated. A pass here does not establish model
        behaviour.
      </p>
      <details>
        <summary>Review failed controls and suggested checks</summary>
        {Object.entries(groups).map(([k, label]) => {
          const affected = Object.keys(m.arms).filter(
            (id) => m.arms[id].failed[k],
          );
          return affected.length ? (
            <p key={k}>
              <strong>
                {label} · {affected.join(", ")}
              </strong>{" "}
              — {advice[k]}
            </p>
          ) : null;
        })}
        <p>
          Failed case references and the timing of each round are included in
          Export summary.
        </p>
      </details>
      {createPortal(
        <div className="matrixPrint">
          <h1>{summary[0]}</h1>
          {summary.slice(1, 7).map((line) => (
            <p key={line}>{line}</p>
          ))}
          <table>
            <thead>
              <tr>
                {heading.slice(0, 5).map((x) => (
                  <th key={x}>{x}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row[0]}>
                  {row.slice(0, 5).map((x, i) => (
                    <td key={i}>{x}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          {summary.slice(7).map((line) => (
            <p key={line}>{line}</p>
          ))}
        </div>,
        document.body,
      )}
    </section>
  );
}
