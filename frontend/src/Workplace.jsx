import React from "react";

const labels = {
  first: "First answer only",
  fixed: "Fixed retries",
  feedback: "Reply feedback",
  qualified: "Topic supplied first",
};

export default function Workplace({ study: s }) {
  const [lower, upper] = s.interval_pp;
  return (
    <section className="deskStudy" aria-label="Workplace validation">
      <h3>How well does feedback handle everyday wording?</h3>
      <p>
        Same offline test for either dataset · {s.tasks} questions across{" "}
        {s.topics} topics. A correct result needs the expected answer and
        source.
      </p>
      <div className="deskGrid">
        {Object.entries(labels).map(([id, label]) => {
          const m = s.methods[id];
          return (
            <div className="deskRow" key={id}>
              <span>{label}</span>
              <div className="deskBar" aria-hidden="true">
                <span
                  style={{
                    width: ((m.solved - m.repaired) * 100) / s.tasks + "%",
                  }}
                />
                <span style={{ width: (m.repaired * 100) / s.tasks + "%" }} />
              </div>
              <strong>
                {m.solved} / {s.tasks}
              </strong>
              <small>
                {m.lookups} lookups · {m.repaired} repaired
              </small>
            </div>
          );
        })}
      </div>
      <p className="simNote">
        Feedback minus fixed retries · {s.delta_pp} percentage points. The 95%
        interval across topics is {lower} to {upper} points.{" "}
        {lower <= 0 && upper >= 0
          ? "This test does not establish a clear advantage."
          : ""}
      </p>
      <details>
        <summary>Inspect the feedback decisions</summary>
        <ol>
          {s.examples.map((r) => (
            <li key={r.question}>
              <strong>{r.question}</strong>
              <p>
                {r.reason} → {r.follow_up}
              </p>
              <b>{r.correct ? "Correct answer and citation" : "Unresolved"}</b>
            </li>
          ))}
        </ol>
      </details>
    </section>
  );
}
