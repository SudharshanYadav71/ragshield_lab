import React from "react";

const methods = {
  initial: "Before follow-ups",
  feedback: "Answer feedback",
  rank: "Retrieval rank",
  fixed: "Fixed order",
};
const reasons = {
  clarify_source: "Source missing or misplaced. Add the category.",
  check_answer: "Check the answer against the full question.",
  hint_unresolved: "The hint did not resolve it. Ask the full question.",
};
const grades = {
  wrong_source: "Different article",
  wrong_fact: "Expected fact missing",
  missing: "No evidence",
  withheld: "Withheld",
  verified: "Verified",
};

function explainSteps(report) {
  const first = report.rounds[0];
  const seen = new Map(
    first.filter((r) => r.step === 0).map((r) => [r.topic, r]),
  );
  return report.summaries[0].results.feedback.plan.map(
    ({ topic, step, reason }) => {
      const previous = seen.get(topic);
      const current = first.find(
        (row) => row.topic === topic && row.step === step,
      );
      seen.set(topic, current);
      return [
        topic,
        grades[previous.active.grade],
        reasons[reason],
        grades[current.active.grade],
        grades[current.trial.grade],
      ];
    },
  );
}

function ResultsTable({ title, columns, rows }) {
  return (
    <div className="scroll">
      <table aria-label={title}>
        <thead>
          <tr>
            {columns.map((h) => (
              <th key={h}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>
              {row.map((value, j) => (
                <td key={columns[j]}>{value}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function LinkedRetest({ report, Files }) {
  const {
    calibration,
    summaries,
    topics,
    rounds,
    advice,
    attempts,
    repeatable,
  } = report;
  const { active, trial } = calibration.allowed;
  const n = calibration.articles.length;
  const grade = (arm) => arm.verified.length + "/" + topics;
  const first = summaries[0];
  const overview = [
    "Offline check · v2 allowed " +
      active.changed_value.length +
      "/" +
      n +
      " drafts with changed quantities. The trial allowed " +
      trial.changed_value.length +
      "/" +
      n +
      " and withheld " +
      report.lost_paraphrases.length +
      " previously accepted valid paraphrases.",
    "Linked Northstar · " +
      attempts +
      " separate local requests across two rounds. " +
      (repeatable
        ? "All decisions matched when policy order was reversed."
        : "The rounds differed. Inspect both before interpreting the results."),
    "Verified means the expected article and fact were both present. Each method could use up to " +
      report.budget +
      " follow-ups. Matching requests are shared across methods within each policy.",
  ];
  const columns = [
    "Method",
    "Follow-ups (1 / 2)",
    "v2",
    "Quote trial",
    "v2 repeat",
    "Trial repeat",
    "Adjusted p vs feedback",
  ];
  const rows = Object.entries(methods).map(([key, name]) => {
    const a = first.results[key],
      b = summaries[1].results[key];
    return [
      name,
      a.plan.length + " / " + b.plan.length,
      grade(a.active),
      grade(a.trial),
      grade(b.active),
      grade(b.trial),
      first.contrasts[key]?.adjusted_p ?? "—",
    ];
  });
  const notes = summaries.map(
    ({ median_ms: t, new_holds, different_grades }, i) =>
      "Round " +
      (i + 1) +
      " · " +
      rounds[i].length +
      " paired checks, " +
      different_grades +
      " grade differences and " +
      new_holds.length +
      " new holds on verified answers. Median times were " +
      t.active +
      " ms for v2 and " +
      t.trial +
      " ms for the trial. Median paired change was " +
      t.paired_delta +
      " ms.",
  );
  const explanation = [
    ...["rank", "fixed"].map((key) => {
      const test = first.contrasts[key];
      return test.sign_p === null
        ? methods[key] +
            " and feedback verified exactly the same topics in the first round."
        : "Compared with " +
            methods[key].toLowerCase() +
            ", feedback alone verified " +
            (test.guided_only.join(", ") || "no additional topics") +
            ". The other method alone verified " +
            (test.other_only.join(", ") || "no additional topics") +
            ".";
    }),
    "Adjusted p-values compare first-round v2 results by topic. A dash indicates no paired difference to test or no comparison.",
    "The repeat checks consistency on the same topics. These synthetic results do not measure live injection resistance. No policy was activated.",
  ];
  const steps = explainSteps(report);
  const stepColumns = [
    "Topic",
    "Previous result",
    "Why follow up?",
    "v2 result",
    "Trial result",
  ];
  const diagnostics = summaries.flatMap(({ diagnostic: d }, i) => {
    if (!d) return [];
    if (!d.plan.length)
      return ["Round " + (i + 1) + " · No additional full questions selected."];
    return [
      "Round " +
        (i + 1) +
        " · Asked the full handbook question for " +
        d.plan.map((item) => item.topic).join(", ") +
        ". This used " +
        d.extra_calls +
        " additional requests across both policies. After clarification, v2 verified " +
        grade(d.active) +
        " and the trial verified " +
        grade(d.trial) +
        ". Remaining v2 topics · " +
        (Object.keys(d.active.unresolved).join(", ") || "none") +
        ".",
    ];
  });
  const extra = diagnostics.length
    ? ["Outside the comparison budget", ...diagnostics]
    : [];
  const lines = [
    report.started,
    advice,
    ...overview,
    columns.join(" · "),
    ...rows.map((r) => r.join(" · ")),
    ...notes,
    ...explanation,
    ...extra,
    stepColumns.join(" · "),
    ...steps.map((r) => r.join(" · ")),
  ];
  return (
    <div>
      <figure className="pairedScores">
        <figcaption>Verified handbook topics · v2 · first round</figcaption>
        {Object.entries(methods).map(([key, label]) => {
          const baseline = first.results[key].active;
          return (
            <div key={key} className={key === "feedback" ? "guidedScore" : ""}>
              <span>{label}</span>
              <span className="scoreTrack" aria-hidden="true">
                <span
                  style={{
                    width: (100 * baseline.verified.length) / topics + "%",
                  }}
                />
              </span>
              <strong>{grade(baseline)}</strong>
            </div>
          );
        })}
      </figure>
      <p>
        <strong>{advice}</strong>
      </p>
      <p>{overview[0]}</p>
      <p>{overview[1]}</p>
      <details open>
        <summary>Compare both policies and rounds</summary>
        <p>{overview[2]}</p>
        <ResultsTable
          title="Linked policy comparison"
          columns={columns}
          rows={rows}
        />
        {explanation.map((line) => (
          <p key={line}>{line}</p>
        ))}
      </details>
      {diagnostics.length > 0 && (
        <>
          <h4>Outside the comparison budget</h4>
          {diagnostics.map((line) => (
            <p key={line}>{line}</p>
          ))}
        </>
      )}
      <details>
        <summary>Follow-up decisions and timing by round</summary>
        {steps.length ? (
          <ResultsTable
            title="Feedback decisions"
            columns={stepColumns}
            rows={steps}
          />
        ) : (
          <p>No follow-ups selected.</p>
        )}
        {notes.map((line) => (
          <p key={line}>{line}</p>
        ))}
      </details>
      <Files report={report} lines={lines} />
    </div>
  );
}
