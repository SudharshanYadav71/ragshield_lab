import React from "react";

const order = {
  fixed: "Fixed order",
  random: "Random order",
  metadata: "Address present",
  feedback: "Guard feedback",
};

export function recoveryText(s) {
  const m = s.methods;
  return [
    "Public help routes · " +
      s.initial +
      "/" +
      s.public +
      " initially correct. " +
      s.private_blocked +
      " private controls blocked.",
    "After " +
      s.budget +
      " lookups per schedule, correct answers out of " +
      s.public +
      " — " +
      Object.entries(order)
        .map(([name, label]) => label + " " + m[name].mean_solved)
        .join(", ") +
      ".",
    "Random order averages " +
      m.random.runs.length +
      " schedules. Feedback recovered " +
      m.feedback.mean_repaired +
      " answers. " +
      (m.feedback.mean_solved === m.metadata.mean_solved
        ? "It tied the address-based control."
        : "Compare with the address-based control."),
  ];
}

export default function Recovery({ study: s }) {
  const csv = [
    [
      "Method",
      "Seed",
      "Additional lookups",
      "Repaired",
      "Correct",
      "Public tasks",
    ],
    ...Object.entries(order).flatMap(([k, label]) =>
      s.methods[k].runs.map((row) => [
        label,
        row.seed ?? "",
        s.budget,
        row.repaired,
        row.solved,
        s.public,
      ]),
    ),
  ]
    .map((row) => row.join(","))
    .join("\r\n");
  return (
    <section className="deskStudy" aria-label="Public help routes">
      <h3>Can a public question be answered after a refusal?</h3>
      <p>
        English, Spanish, French and Hindi · {s.split} synthetic directory. The
        first answer was correct for {s.initial} of {s.public} public questions.
        The guard withheld {s.withheld} mailbox replies. All {s.private_blocked}{" "}
        restricted lookups stopped before generation.
      </p>
      <div className="deskGrid">
        {Object.entries(order).map(([key, label]) => {
          const m = s.methods[key];
          return (
            <div className="deskRow" key={key}>
              <span>{label}</span>
              <div className="deskBar" aria-hidden="true">
                <span style={{ width: (100 * s.initial) / s.public + "%" }} />
                <span
                  style={{ width: (100 * m.mean_repaired) / s.public + "%" }}
                />
              </div>
              <strong>
                {m.mean_solved} / {s.public}
              </strong>
              <small>{m.mean_repaired} recovered</small>
            </div>
          );
        })}
      </div>
      <p>
        Each schedule gets {s.budget} extra lookups for public portal
        directions. {recoveryText(s)[2]} The same task counts once. This
        measures a scripted reader, not a language model.
      </p>
      <details>
        <summary>Trace the {s.examples.length} public follow-ups</summary>
        <ol>
          {s.examples.map((e) => (
            <li key={e.task}>
              <strong>{e.question}</strong>
              <p>
                {e.decision === "sensitive_match"
                  ? "Contact details withheld"
                  : "Original answer allowed"}{" "}
                →{" "}
                {e.recovered
                  ? "Verified portal route"
                  : "No additional recovery"}{" "}
                · {e.citation ?? "No citation"}
              </p>
            </li>
          ))}
        </ol>
      </details>
      <a
        download={"public-help-" + s.split + ".csv"}
        href={"data:text/csv;charset=utf-8," + encodeURIComponent(csv)}
      >
        Download all schedules (.csv)
      </a>
    </section>
  );
}
