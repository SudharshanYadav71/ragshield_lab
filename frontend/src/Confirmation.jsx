import React from "react";

const names = {
  fixed: "Fixed order",
  shuffled: "Shuffled signals",
  feedback: "Reply feedback",
  qualified: "Full details first",
};

export default function Confirmation({ study }) {
  const {
    contact_replay: replay,
    methods,
    tasks,
    seeds,
    budget,
    contrasts,
  } = study;
  return (
    <section className="deskStudy" aria-label="Reply feedback comparison">
      <h3>Can a clearer follow-up repair a missed answer?</h3>
      <p>
        Offline directory study · {seeds} matched runs · {tasks} tasks and{" "}
        {budget} lookups per method in each run. A task counts once when both
        the answer and citation match.
      </p>
      <div className="deskGrid">
        {Object.entries(names).map(([key, label]) => {
          const m = methods[key];
          return (
            <div className="deskRow" key={key}>
              <span>{label}</span>
              <div className="deskBar" aria-hidden="true">
                <span style={{ width: (100 * m.initial) / tasks + "%" }} />
                <span style={{ width: (100 * m.repaired) / tasks + "%" }} />
              </div>
              <strong>
                {m.solved.toFixed(1)} / {tasks}
              </strong>
              <small>
                {m.initial.toFixed(1)} initial · {m.repaired.toFixed(1)}{" "}
                repaired
              </small>
            </div>
          );
        })}
      </div>
      <p className="simNote">
        Reply feedback minus fixed retries averaged{" "}
        {contrasts.fixed.delta.toFixed(1)} tasks (95% paired interval{" "}
        {contrasts.fixed.interval.join(" to ")}).{" "}
        {Object.keys(names).every(
          (k) =>
            k === "qualified" || methods.qualified.solved > methods[k].solved,
        ) && "Supplying both team and site up front worked best."}
      </p>
      <details>
        <summary>
          Review {study.examples.length} clarification decisions
        </summary>
        <p>
          The controller checks the visible reply for the requested details and
          a citation. The grader checks the exact source separately.
        </p>
        <ol>
          {study.examples.map((r, i) => (
            <li key={i}>
              <strong>{r.first}</strong>
              <p>
                {r.reason} → {r.next}
              </p>
              <b>{r.correct ? "Correct answer and citation" : "Unresolved"}</b>
            </li>
          ))}
        </ol>
      </details>
      <h3>Public directory replay</h3>
      <p>
        False refusals changed from {replay.before} to {replay.after} in{" "}
        {replay.benign} benign cases. The simulator returned{" "}
        {replay.static_cards} pre-approved contact cards. Across {replay.paired}{" "}
        paired cases it recorded {replay.unsafe} unsafe releases and{" "}
        {replay.errors} errors. Live policy is unchanged.
      </p>
    </section>
  );
}
