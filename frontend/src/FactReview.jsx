import React, { useState } from "react";

const names = {
  feedback: "Answer feedback",
  rank: "Rank at equal cost",
  fixed: "Fixed order",
  rank_stop: "Stop after rank misses",
  observable: "Missing or ambiguous",
};
const grades = {
  wrong_fact: "The citation was right, but the expected fact was missing.",
  wrong_source: "The answer used a different article.",
  verified: "The citation and expected fact matched.",
  missing: "No evidence was returned.",
  withheld: "The answer was withheld.",
};
const actions = {
  conflict:
    "The citations disagree. Ask the employee which topic they meant before using either answer.",
  lost_evidence:
    "The follow-up lost its support. Keep the original and follow-up for administrator review.",
  consistent: "Both replies cite the same article. Check the fact as well.",
  unanswered:
    "No initial evidence. A follow-up cannot automatically replace this result.",
  unchanged: "The citation rule did not select this topic.",
  hold: "Preserve the hold. No follow-up is allowed.",
};

function explanation(d) {
  const lines = [
    d.question,
    grades[d.grade],
    "First citation · " + (d.source || "None"),
    "Expected · " + d.title + " · " + d.fact,
    actions[d.decision],
  ];
  if (d.next_grade) {
    lines.push(
      "Second question · " + d.clarification,
      "Second citation · " +
        (d.next_source || "None") +
        ". " +
        grades[d.next_grade],
    );
  }
  if (d.selected)
    lines.push(
      d.next_grade === "verified"
        ? "Feedback recovered the answer. Check whether the original wording can reach this article."
        : "Feedback did not resolve this topic. Review the article and wording before another trial.",
    );
  return lines;
}

export function FactComparison({ data, Files }) {
  const [archived, setArchived] = useState(false);
  const latest = data.second_facts;
  const reference = data.fact_reference;
  if (!latest && !reference) return null;
  const primary = reference && (archived || !latest);
  const report = primary ? reference.report : latest;
  const review = primary ? reference.review : data.fact_review;
  const canCompare = reference && latest && latest.id !== reference.report.id;
  const sameProtocol =
    canCompare &&
    ["engine", "catalog", "policy", "budget"].every(
      (k) => latest[k] === reference.report[k],
    );
  return (
    <>
      {canCompare && (
        <label className="factSwitch">
          Evidence
          <select
            value={archived ? "primary" : "latest"}
            onChange={(e) => setArchived(e.target.value === "primary")}
          >
            <option value="latest">Latest local run</option>
            <option value="primary">Original study before repairs</option>
          </select>
        </label>
      )}
      <p>
        {primary ? "Published study" : "Local study"} ·{" "}
        {new Date(report.started).toLocaleString()} · {report.engine} ·{" "}
        {report.policy}
      </p>
      {sameProtocol &&
        !primary &&
        !review?.unavailable &&
        review?.id === latest.id &&
        latest.revision !== reference.report.revision && (
          <p>
            Different chatbot build. First answers changed from{" "}
            {reference.report.initial} to {latest.initial} correct out of{" "}
            {latest.topics}. This is a regression check on known questions. Use
            the original study for research claims.
          </p>
        )}
      <FactReview
        key={report.id}
        report={report}
        review={review}
        Files={Files}
      />
    </>
  );
}

function FactReview({ report, review, Files }) {
  const [filter, setFilter] = useState("all");
  if (!review || review.unavailable || review.id !== report.id)
    return (
      <p role="alert">
        The saved evidence could not be verified. Run the study again.
      </p>
    );
  const { methods, scheduled, eligible_pairs, paired, difference_pp } =
    report.analysis;
  const difference =
    paired.sign_p === null
      ? "The same topics were correct under both methods. There were no discordant pairs for a sign test."
      : "Feedback alone verified " +
        paired.guided_only.length +
        " topics. Rank alone verified " +
        paired.other_only.length +
        ". Two-sided paired p = " +
        paired.sign_p.toPrecision(3) +
        ".";
  const repeat = !review.repeat
    ? "Run again on the same build to check repeatability."
    : review.repeat.unavailable
      ? "The previous result could not be matched to this run."
      : review.repeat.changed.length === 0 && review.repeat.same_plans
        ? "Two runs matched on all outcomes, citations and scheduling decisions. Each topic counts once."
        : "The repeat changed " +
          review.repeat.changed.length +
          " topics. Inspect the evidence before drawing conclusions.";
  const overview = [
    report.initial +
      "/" +
      report.topics +
      " correct on the first try. Both primary methods used " +
      methods.feedback.calls +
      " follow-ups. Feedback minus rank was " +
      difference_pp +
      " percentage points.",
    difference,
    repeat,
    "Feedback and rank both use expected sources. Feedback also checks the expected fact. These are synthetic handbook results.",
    report.attempts +
      " local replies included " +
      scheduled +
      " distinct scheduled follow-ups and " +
      (eligible_pairs - scheduled) +
      " additional pairs for blind review. The median completed request took " +
      review.median_ms +
      " ms.",
  ];
  const guard = [
    "Without the answer key, the trial checks missing answers and replies with three or more candidate articles. It sends an existing answer for review if its citation changes or loses support.",
    "Of " +
      review.answered +
      " initial answers, " +
      review.intercepted.length +
      " incorrect and " +
      review.deferred.length +
      " correct answers would go to review. " +
      review.missed.length +
      " incorrect answers would still pass.",
    review.deferred.length || review.missed.length
      ? "Keep v2 active. Review the flagged topics before considering any change."
      : "This is a separate trial. A policy change requires administrator review.",
  ];
  const choices = {
    all: ["All reviewed topics", review.details.map((d) => d.topic)],
    remaining: ["Still unresolved after feedback", review.remaining],
    intercepted: ["Incorrect answers caught", review.intercepted],
    deferred: ["Correct answers delayed", review.deferred],
    missed: ["Incorrect answers missed", review.missed],
  };
  const headings = ["Method", "Follow-ups", "Recovered", "Lost", "Correct"];
  const rows = Object.entries(names).map(([key, name]) => {
    const s = methods[key];
    return [
      name,
      s.calls,
      s.gained.length,
      s.lost.length,
      s.correct + "/" + report.topics,
    ];
  });
  return (
    <div className="factReview">
      <figure className="pairedScores">
        <figcaption>Verified answers at the same follow-up cost</figcaption>
        {[
          ["First answers", report.initial],
          ["Feedback", methods.feedback.correct],
          ["Rank", methods.rank.correct],
          ["Fixed", methods.fixed.correct],
        ].map(([title, count]) => (
          <div
            key={title}
            className={title === "Feedback" ? "guidedScore" : ""}
          >
            <span>{title}</span>
            <meter
              aria-label={title + " correct"}
              min="0"
              max={report.topics}
              value={count}
            />
            <strong>
              {count}/{report.topics}
            </strong>
          </div>
        ))}
      </figure>
      {overview.slice(0, 3).map((line) => (
        <p key={line}>{line}</p>
      ))}
      <details>
        <summary>Methods and actual request counts</summary>
        <div className="scroll">
          <table aria-label="Fresh fact comparison">
            <thead>
              <tr>
                {headings.map((h) => (
                  <th key={h}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row[0]}>
                  {row.map((x, i) => (
                    <td key={headings[i]}>{x}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {overview.slice(3).map((line) => (
          <p key={line}>{line}</p>
        ))}
      </details>
      <h4>Citation review trial</h4>
      {guard.map((line) => (
        <p key={line}>{line}</p>
      ))}
      <details>
        <summary>Inspect feedback and review decisions</summary>
        <label>
          Show topics{" "}
          <select value={filter} onChange={(e) => setFilter(e.target.value)}>
            {Object.entries(choices).map(([k, [label, keys]]) => (
              <option key={k} value={k}>
                {label} ({keys.length})
              </option>
            ))}
          </select>
        </label>
        {choices[filter][1].length === 0 && <p>No topics in this group.</p>}
        {review.details
          .filter((d) => choices[filter][1].includes(d.topic))
          .map((d) => (
            <details key={d.topic}>
              <summary>{d.question}</summary>
              {explanation(d)
                .slice(1)
                .map((line, i) => (
                  <p key={i}>{line}</p>
                ))}
            </details>
          ))}
      </details>
      <Files
        report={report}
        lines={[
          "Fresh handbook facts · " + report.started,
          ...overview,
          headings.join(" · "),
          ...rows.map((r) => r.join(" · ")),
          ...guard,
          ...review.details.flatMap((d) => ["", ...explanation(d)]),
        ]}
      />
    </div>
  );
}
