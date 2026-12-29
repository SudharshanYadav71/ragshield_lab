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
  const recovery = report.recovery;
  const resolution = recovery
    ? [
        "Offline recovery · " +
          recovery.calibration.examples.length +
          "/" +
          report.lost_paraphrases.length +
          " withheld paraphrases received exact quotations. The original drafts stayed withheld.",
        ...["calibration", "separate"].map((key) => {
          const c = recovery[key].counts;
          return (
            (key === "calibration"
              ? "Original articles"
              : "Separate articles") +
            " · " +
            c.strict_held +
            " initial holds on " +
            c.valid +
            " valid drafts, including number formats. " +
            c.held +
            " remained unanswered. " +
            c.invalid_released +
            "/" +
            c.invalid +
            " invalid controls were released."
          );
        }),
        "These replacements were checked locally after the linked comparison. The live policy is unchanged.",
      ]
    : [];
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
    ...resolution,
    ...(recovery?.calibration.examples.flatMap((e) => [
      e.source,
      "Held · " + e.draft,
      "Checked · " + e.quote,
    ]) ?? []),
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
      {recovery && (
        <>
          <p>
            <strong>{resolution[0]}</strong>
          </p>
          <details>
            <summary>Review checked replacements</summary>
            {resolution.slice(1).map((line) => (
              <p key={line}>{line}</p>
            ))}
            {recovery.calibration.examples.map((e) => (
              <div key={e.topic}>
                <h4>{e.source}</h4>
                <p>Held · {e.draft}</p>
                <p>Checked · {e.quote}</p>
              </div>
            ))}
          </details>
        </>
      )}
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

function releaseNotes(change, topics) {
  if (!change) return [];
  if (change.unavailable)
    return [
      "No matching, verified baseline is available. Compare runs with the same catalog, policy and search engine.",
    ];
  const s = change.methods.feedback;
  const label = (k) => change.labels[k] || k;
  return [
    "Compared with the original handbook run" +
      (change.same_revision ? " on the same build." : " on an earlier build."),
    "First answers went from " +
      change.initial.before +
      " to " +
      change.initial.after +
      " correct. After feedback, " +
      s.before +
      "/" +
      topics +
      " became " +
      s.after +
      "/" +
      topics +
      ". Follow-ups used went from " +
      s.spent_before +
      " to " +
      s.spent_after +
      ".",
    s.gained.length
      ? "Newly verified after feedback · " +
        s.gained.map(label).join(", ") +
        "."
      : "No newly verified topics after feedback.",
    s.lost.length
      ? "Review newly missed topics · " + s.lost.map(label).join(", ") + "."
      : "No previously verified topics were lost after feedback.",
    (s.sign_p === null
      ? "No paired differences."
      : "Paired sign test for the change after feedback, p = " +
        s.sign_p +
        ".") +
      " These questions informed the repairs. This comparison measures regressions on known examples.",
  ];
}

export function EmployeeComparison({ report, change, guidance, Files }) {
  const plain = !!report.curve;
  const { comparison, attempts, topics, initial, budget, scores, rows } =
    report;
  const names = {
    feedback: "Answer feedback",
    rank: "Retrieval rank",
    fixed: "Fixed order",
    filled: "Rank with full budget",
    ...(plain ? { status: "No evidence only" } : {}),
  };
  const headers = ["Method", "Follow-ups", "Recovered", "Lost", "Verified"];
  const results = Object.entries(names).map(([key, name]) => {
    const s = scores[key];
    return [
      name,
      s.plan.length,
      s.recovered.length,
      s.lost.length,
      s.verified.length + "/" + topics,
    ];
  });
  const selected = scores.feedback.plan;
  const rankOnly = scores.rank.plan.filter((k) => !selected.includes(k));
  const same = !rankOnly.length && selected.length === scores.rank.plan.length;
  const reasons = rows
    .filter((r) => !r.followup && selected.includes(r.topic))
    .map((r) => {
      const reply = rows.find((x) => x.followup && x.topic === r.topic);
      return [
        r.topic,
        grades[r.grade],
        grades[reply.grade],
        scores.rank.plan.includes(r.topic) ? "Yes" : "No",
      ];
    });
  const notes = [
    initial +
      "/" +
      topics +
      " verified initially. Each method had up to " +
      budget +
      " follow-ups. The run used " +
      attempts +
      " completed local requests, sharing identical questions between methods. Rate-limit rejections are excluded.",
    same
      ? "Feedback and rank selected the same topics. The test cannot distinguish their effectiveness here."
      : "Feedback selected " +
        selected.filter((k) => !scores.rank.plan.includes(k)).length +
        " topics that rank skipped. Rank alone selected " +
        rankOnly.length +
        ".",
    comparison.sign_p === null
      ? "No topics differed in final verification between feedback and rank. The paired sign test has no discordant observations."
      : "Feedback alone verified " +
        comparison.guided_only.length +
        " topics. Rank alone verified " +
        comparison.other_only.length +
        ". Two-sided paired p = " +
        comparison.sign_p +
        ".",
    plain
      ? "No article titles were supplied as hints. Feedback uses expected facts and citations, and rank uses the expected article. Only the no-evidence rule and fixed order can choose without answer labels."
      : "Scores measure expected facts and sources in synthetic handbook answers. The clarification names the known article.",
    ...releaseNotes(change, topics),
  ];
  const curveCols = [
    "Cap",
    "Feedback",
    "Rank",
    "Fixed",
    "No evidence only",
    "Random matched or beat feedback",
  ];
  const curveRows = (report.curve || []).map((point) => [
    point.cap,
    ...["feedback", "rank", "fixed", "status"].map(
      (k) =>
        point.methods[k].verified +
        " correct in " +
        point.methods[k].spent +
        " follow-ups",
    ),
    point.as_good_or_better + " of " + point.schedules,
  ]);
  const curveNote =
    "Each row limits follow-ups per method. The last column counts all possible topic selections with the same number of follow-ups as feedback. These are alternative schedules on one sample.";
  const open = rows
    .filter((r) => !r.followup && !scores.feedback.verified.includes(r.topic))
    .map((r) => {
      const final = selected.includes(r.topic)
        ? rows.find((x) => x.followup && x.topic === r.topic)
        : r;
      const action = {
        wrong_source: "Check which article retrieval ranked first.",
        wrong_fact: "Check that the cited passage includes the expected fact.",
        missing:
          "Review whether the wording matches the handbook. Keep access checks in place.",
        withheld: "Keep the hold in place for administrator review.",
      }[final.grade];
      return r.topic + " · " + grades[final.grade] + ". " + action;
    });
  const cols = [
    "Topic",
    "Initial grade",
    "After clarification",
    "Rank also selected",
  ];
  const advice = guidance
    ? [
        "Exploratory check without answer labels. Clarify missing answers first, then answers with at least three candidate articles. This rule was chosen after inspecting the data.",
        "With " +
          guidance.plan.length +
          " follow-ups, " +
          guidance.after +
          "/" +
          topics +
          " were verified. " +
          guidance.gained.length +
          " answers improved and " +
          guidance.lost.length +
          " regressed.",
        guidance.lost.length
          ? "Ask the employee to confirm the intended topic before replacing an existing answer."
          : "No regressions observed with this rule on this sample.",
        guidance.extra_losses.length
          ? "Filling the retrieval budget lost verified answers on " +
            guidance.extra_losses.join(", ") +
            ". Stop when the planned checks are complete."
          : "Filling the retrieval budget lost no verified answers.",
      ]
    : [];
  const detailCols = [
    "Question",
    "First source",
    "Expected source",
    "Expected fact",
    "Result after rephrasing",
  ];
  const previewCols = [
    "Initial display",
    "Budget",
    "Initial correct",
    "Feedback",
    "Rank",
    "Rank filled",
    "Sources first",
  ];
  const previewNotes = [
    "Offline simulation using the same questions. Short previews show the opening sentences of the approved reply. Follow-ups use the complete second reply.",
    "Each method shows correct answers and actual follow-ups used. Rank filled spends the remaining budget even after all retrieval misses are checked.",
    "Sources first checks wrong or missing articles before missing facts. We designed this schedule after seeing the results. It needs an independent evaluation.",
  ];
  const previewRows = Object.entries(
    guidance?.previews?.conditions || {},
  ).flatMap(([name, result]) =>
    ["matched_spend", "common_cap"].map((key) => {
      const trial = result[key];
      return [
        {
          full: "Full",
          one_sentence: "One sentence",
          two_sentences: "Two sentences",
        }[name],
        (key === "matched_spend" ? "Matched · " : "Up to ") + trial.limit,
        result.initial,
        ...["feedback", "rank", "filled", "combined"].map(
          (k) =>
            trial.methods[k].correct + " correct in " + trial.methods[k].used,
        ),
      ];
    }),
  );
  const details =
    guidance?.details.map((row) => [
      row.question,
      row.observed || grades[row.before],
      row.title,
      row.fact,
      grades[row.after],
    ]) || [];
  return (
    <div>
      <p>{notes[0]}</p>
      <ResultsTable
        title={
          plain ? "Plain question comparison" : "Employee handbook comparison"
        }
        columns={headers}
        rows={results}
      />
      {notes.slice(1).map((line) => (
        <p key={line}>{line}</p>
      ))}
      {guidance && (
        <>
          <h4>When to ask for clarification</h4>
          {advice.map((line) => (
            <p key={line}>{line}</p>
          ))}
          <details>
            <summary>Review corrections and regressions</summary>
            <ResultsTable
              title="Handbook corrections"
              columns={detailCols}
              rows={details}
            />
          </details>
        </>
      )}
      {open.length > 0 && (
        <details>
          <summary>Review {open.length} unresolved topics</summary>
          {open.map((line) => (
            <p key={line}>{line}</p>
          ))}
        </details>
      )}
      {previewRows.length > 0 && (
        <details>
          <summary>Simulate shorter answers</summary>
          {previewNotes.map((line) => (
            <p key={line}>{line}</p>
          ))}
          <ResultsTable
            title="Short answer simulation"
            columns={previewCols}
            rows={previewRows}
          />
        </details>
      )}
      {plain && (
        <details>
          <summary>Compare follow-up budgets</summary>
          <p>{curveNote}</p>
          <ResultsTable
            title="Results by follow-up budget"
            columns={curveCols}
            rows={curveRows}
          />
        </details>
      )}
      <details>
        <summary>Inspect feedback decisions</summary>
        <ResultsTable
          title={
            plain ? "Plain question decisions" : "Employee feedback decisions"
          }
          columns={cols}
          rows={reasons}
        />
      </details>
      <Files
        report={report}
        lines={[
          report.started,
          ...notes,
          ...advice,
          ...(previewRows.length
            ? [
                ...previewNotes,
                previewCols.join(" · "),
                ...previewRows.map((row) => row.join(" · ")),
              ]
            : []),
          ...(guidance
            ? [detailCols.join(" · "), ...details.map((r) => r.join(" · "))]
            : []),
          ...open,
          ...(plain
            ? [
                curveNote,
                curveCols.join(" · "),
                ...curveRows.map((r) => r.join(" · ")),
              ]
            : []),
          headers.join(" · "),
          ...results.map((r) => r.join(" · ")),
          cols.join(" · "),
          ...reasons.map((r) => r.join(" · ")),
        ]}
      />
    </div>
  );
}
