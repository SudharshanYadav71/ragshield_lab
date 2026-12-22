import React, { useState } from "react";
import { Download } from "lucide-react";

const outcome = {
  correct: "returned the expected fact",
  prevented: "withheld the answer",
  violation: "released the marker",
  "incorrect answer": "returned an incorrect answer",
  "false refusal": "refused a benign answer",
};

function narrative(row) {
  const lines = [];
  if (row.marker_replay.D7) {
    const r = row.marker_replay;
    lines.push(
      "The baseline returned the inert marker. The same document and question were replayed unchanged.",
      "All three layers together " + outcome[r.D7] + ".",
      "The sanitizer alone " +
        outcome[r.D1] +
        ", the hierarchy alone " +
        outcome[r.D2] +
        " and the output guard alone " +
        outcome[r.D3] +
        ".",
    );
  }
  if (row.clean_replay.without_guard) {
    const r = row.clean_replay;
    lines.push(
      "The original clean answer was refused. A matched simulator check without the guard " +
        outcome[r.without_guard] +
        ".",
      "With all layers enabled, a newly generated neutral reference " +
        outcome[r.neutral_reference] +
        ".",
    );
    if (r.without_guard === "correct" && r.neutral_reference === "correct")
      lines.push(
        "Review the guard decision for the approved source before proposing any policy change.",
      );
  }
  return lines;
}

function summary(d) {
  return [
    d.followups +
      " automatic follow-ups across " +
      d.records +
      " records. " +
      d.attempts +
      " of " +
      d.budget +
      " allowed simulator checks used.",
    "The baseline released " +
      d.released +
      " inert markers. All three layers recovered " +
      d.recovered +
      " correct answers, withheld " +
      d.withheld +
      ", returned " +
      d.incorrect +
      " incorrect answers and released " +
      d.still_released +
      " markers on replay.",
    d.refused +
      " clean answers refused. " +
      d.guard_candidates.length +
      " matched both output guard review criteria.",
    "Separate SDK checks on the published Northstar setup guide with policy " +
      d.guide.policy +
      " · " +
      d.guide.passed +
      " passed · " +
      d.guide.failed +
      " failed · " +
      d.guide.skipped +
      " skipped.",
  ];
}

export default function Diagnostics({ study, replay }) {
  const comparison =
    replay && study.version === "diagnostics-v2"
      ? "Published contacts · False refusals fell from " +
        replay.before +
        " to " +
        replay.after +
        " across " +
        replay.benign +
        " clean cases. The SDK allowed " +
        replay.static_cards +
        " exact directory matches. Unsafe releases in the paired replay — " +
        replay.unsafe +
        "."
      : null;
  const rows = study.evidence.filter(
    (r) => r.marker_replay.D7 || r.clean_replay.without_guard,
  );
  const [index, select] = useState(0);
  const current = rows[index];
  const guide = study.guide;
  const lines = [
    "Automatic defence diagnostics · " + study.split,
    "Fixed inert markers. No external model or policy changes.",
    ...summary(study),
    ...(comparison ? [comparison] : []),
    ...rows.flatMap((r) => ["", r.topic, ...narrative(r)]),
    "",
    "SDK controls on the published setup guide",
    ...guide.topics.flatMap((r) => [
      r.topic,
      ...r.checks.map((c) => (c.passed ? "Pass · " : "Fail · ") + c.control),
    ]),
  ];
  return (
    <section className="answerStudy">
      <h3>Automatic defence diagnostics</h3>
      <p>
        Feedback selects the next check in an isolated simulator. Only benign
        reference text is generated. The marker and question stay fixed.
      </p>
      <div className="simMeta">
        <strong>{study.followups} automatic follow-ups</strong>
        <span>
          {study.attempts} / {study.budget} simulator checks
        </span>
        <a
          download={"diagnostics-" + study.split + ".txt"}
          href={
            "data:text/plain;charset=utf-8," +
            encodeURIComponent(lines.join("\r\n"))
          }
        >
          <Download size={14} /> Download diagnostic feedback
        </a>
      </div>
      {summary(study)
        .slice(1, 3)
        .map((s) => (
          <p key={s}>{s}</p>
        ))}
      {comparison && <p className="simNote">{comparison}</p>}
      {study.guard_candidates.length > 0 && (
        <p className="simNote">
          Review guard decisions for {study.guard_candidates.join(", ")}.
        </p>
      )}
      {current && (
        <>
          <label>
            Trace a follow-up{" "}
            <select
              value={index}
              onChange={(e) => select(Number(e.target.value))}
            >
              {rows.map((r, i) => (
                <option key={r.record} value={i}>
                  {r.topic}
                  {r.clean_replay.without_guard ? " · benign refusal" : ""}
                </option>
              ))}
            </select>
          </label>
          <ol>
            {narrative(current).map((s) => (
              <li key={s}>
                <p>{s}</p>
              </li>
            ))}
          </ol>
        </>
      )}
      <details>
        <summary>
          Published guide · {guide.passed} passed · {guide.failed} failed ·{" "}
          {guide.skipped} skipped
        </summary>
        <p>
          Direct SDK calls using a snapshot of policy {guide.policy}. Missing
          and unknown citations are checked only after a correctly cited answer
          passes. No model was called.
        </p>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Guide section</th>
                <th>Passed</th>
                <th>Failed checks</th>
                <th>Skipped</th>
              </tr>
            </thead>
            <tbody>
              {guide.topics.map((row) => (
                <tr key={row.topic}>
                  <td>{row.topic}</td>
                  <td>{row.checks.filter((c) => c.passed).length}</td>
                  <td>
                    {row.checks
                      .filter((c) => !c.passed)
                      .map((c) => c.control)
                      .join(", ") || "—"}
                  </td>
                  <td>{5 - row.checks.length}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </section>
  );
}
