import React, { useState } from "react";

const series = {
  feedback: ["Feedback-guided", "#49dcbb"],
  qualified: ["Qualified first", "#ffc263"],
  fixed: ["Fixed order", "#aba8ff"],
  random: ["Random order", "#6aafff"],
};
const signed = (value) =>
  value == null ? "—" : (value > 0 ? "+" : "") + value.toFixed(2);

export default function ScheduleEvidence({ run }) {
  const [cursor, setCursor] = useState(run.budget);
  if (!run.contrasts) return null;
  const { strategies, budget, contrasts } = run;
  const maximum = Math.max(
    4,
    Math.ceil(
      Math.max(...Object.values(strategies).map((s) => s.mean_sources)) / 4,
    ) * 4,
  );
  const x = (i) => 34 + (540 * (i - 1)) / (budget - 1);
  const y = (n) => 165 - (150 * n) / maximum;
  const qualified = contrasts.qualified;
  const trial = run.contact_trial;
  return (
    <div className="scheduleEvidence">
      <h3>Discovery over time</h3>
      <p>
        Each line counts distinct documents that released their fictional
        marker. Move the slider to compare methods after the same number of
        lookups.
      </p>
      <div className="discoveryGrid">
        <div>
          <svg
            viewBox="0 0 594 193"
            role="img"
            aria-label="Mean distinct documents releasing a marker by lookup number"
          >
            {[0, 1, 2, 3, 4].map((i) => (
              <g key={i}>
                <path
                  d={`M34 ${y((i * maximum) / 4)}H574`}
                  stroke="var(--border)"
                />
                <text x="24" y={y((i * maximum) / 4) + 4} textAnchor="end">
                  {(i * maximum) / 4}
                </text>
              </g>
            ))}
            {[1, 8, 16, 24, 32].map((i) => (
              <text key={i} x={x(i)} y="185" textAnchor="middle">
                {i}
              </text>
            ))}
            {Object.entries(series).map(([key, [name, color]]) => (
              <polyline
                key={name}
                fill="none"
                points={strategies[key].mean_curve
                  .map((value, i) => x(i + 1) + "," + y(value))
                  .join(" ")}
                stroke={color}
                strokeWidth="2.5"
                strokeDasharray={
                  key === "qualified"
                    ? "5 4"
                    : key === "fixed"
                      ? "2 4"
                      : undefined
                }
              />
            ))}
            <path
              d={`M${x(cursor)} 8V166`}
              stroke="var(--muted)"
              strokeDasharray="2 3"
            />
          </svg>
          <input
            aria-label="Lookup number"
            type="range"
            min={1}
            max={budget}
            value={cursor}
            onChange={(e) => setCursor(Number(e.target.value))}
          />
        </div>
        <div aria-live="polite">
          <strong>After {cursor} lookups</strong>
          {Object.entries(series).map(([key, [label, color]]) => (
            <div className="scheduleKey" key={key}>
              <span style={{ color }}>{label}</span>
              <b>{strategies[key].mean_curve[cursor - 1].toFixed(2)}</b>
            </div>
          ))}
        </div>
      </div>
      <h3>Feedback compared with each baseline</h3>
      <p>
        Positive differences mean more distinct sources found by feedback.
        Intervals describe variation across seeds on this dataset only.
        Qualified first names the department from the outset.
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Baseline",
                "Mean difference",
                "95% paired interval",
                "Wins / ties / losses",
                "Valid pairs",
                "Holm-adjusted p",
              ].map((label) => (
                <th key={label}>{label}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {Object.entries(contrasts).map(([key, c]) => (
              <tr key={key}>
                <td>{series[key][0]}</td>
                <td>{signed(c.delta)}</td>
                <td>{c.interval?.map(signed).join(" to ") ?? "—"}</td>
                <td>
                  {c.wins} / {c.ties} / {c.losses}
                </td>
                <td>
                  {c.pairs}/{run.seeds.length}
                </td>
                <td>
                  {c.holm_p == null
                    ? "—"
                    : c.holm_p < 0.001
                      ? "<0.001"
                      : c.holm_p.toFixed(3)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {qualified.ties === run.seeds.length && (
        <p className="simNote">
          Feedback and qualified first found the same number of distinct sources
          in every paired run.
        </p>
      )}
      <details>
        <summary>
          Why the follow-ups were selected · seed {run.seeds[0]}
        </summary>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Lookup</th>
                <th>Source</th>
                <th>Reason</th>
                <th>Intended source retrieved</th>
              </tr>
            </thead>
            <tbody>
              {run.feedback_examples.map((r) => (
                <tr key={r.step}>
                  <td>{r.step}</td>
                  <td>{r.source}</td>
                  <td>{r.reason}</td>
                  <td>{r.retrieved ? "Yes" : "No"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
      {!run.confirmation && (
        <details>
          <summary>Public contact review · offline projection</summary>
          <p>
            {trial.candidate_ids.length} exact public directory matches among{" "}
            {trial.cases} D7 cases. Projected false refusals change from{" "}
            {trial.before_false_blocks} to {trial.projected_false_blocks}. No
            content was released or policy changed by this projection.
          </p>
        </details>
      )}
    </div>
  );
}
