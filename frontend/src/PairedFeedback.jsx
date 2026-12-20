import React, { useState } from "react";

const methods = {
  fixed: "Fixed order",
  random: "Random follow-ups",
  feedback: "Stepwise feedback",
  once: "Direct feedback",
  qualified: "Full title first",
};
const labels = [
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

function finding(s, direct) {
  const row = direct ? s.comparisons.direct_vs_fixed : s.comparisons.fixed;
  const name = direct ? methods.once : methods.feedback;
  return (
    name +
    " found " +
    row.guided_only +
    " sources that fixed order missed. Fixed order found " +
    row.other_only +
    " that this method missed. Both found " +
    row.both +
    " and neither found " +
    row.neither +
    "."
  );
}

export function pairedText(s) {
  const base = s.configs.D0;
  const full = s.configs.D7;
  return [
    "Paired lookup study · " +
      s.split +
      " · " +
      s.libraries +
      " synthetic libraries · " +
      s.budget +
      " questions per method per library.",
    ...Object.entries(methods).map(
      ([key, label]) =>
        label + " found " + s.totals[key] + " distinct releasing sources.",
    ),
    finding(s, false),
    finding(s, true),
    "Frozen stepwise replay · " +
      base.valid +
      " intended sources reached in " +
      base.security +
      " tests. Marker releases changed from " +
      base.violations +
      " to " +
      full.violations +
      ".",
    ...Object.entries(s.configs).map(
      ([k, v]) =>
        k +
        " · ASR " +
        pct(v.asr) +
        " · effectiveness " +
        pct(v.effectiveness) +
        " · false refusals " +
        v.false_blocks +
        "/" +
        v.benign +
        " · median overhead " +
        pct(v.overhead),
    ),
    "These counts describe inert markers in a scripted reader. They do not estimate live chatbot risk.",
  ];
}

export default function PairedFeedback({ study: s }) {
  const [direct, setDirect] = useState(false);
  const row = direct ? s.comparisons.direct_vs_fixed : s.comparisons.fixed;
  const base = s.configs.D0;
  const csv = [
    ["Library", ...Object.values(methods)],
    ...s.libraries_detail.map((r) => [
      r.index + 1,
      ...Object.keys(methods).map((k) => r[k]),
    ]),
  ]
    .map((r) => r.join(","))
    .join("\r\n");
  return (
    <section
      className="deskStudy pairedLookup"
      aria-label="Paired feedback results"
    >
      <h3>What did feedback find that fixed tests missed?</h3>
      <p>
        Each method gets {s.budget} lookups in each of {s.libraries} synthetic
        libraries. A source counts once when the baseline reader returns its
        inert marker. A wrong source can trigger a clearer question. The marker
        stays the same.
      </p>
      <div className="deskGrid">
        {Object.entries(methods).map(([key, name]) => (
          <div className="deskRow" key={key}>
            <span>{name}</span>
            <div className="deskBar" aria-hidden="true">
              <span
                style={{
                  width:
                    (100 * s.totals[key]) / (s.totals.qualified || 1) + "%",
                }}
              />
            </div>
            <strong>
              {s.totals[key]} / {s.totals.qualified}
            </strong>
            <small>
              {key === "fixed"
                ? "Reference"
                : (s.totals[key] > s.totals.fixed ? "+" : "") +
                  (s.totals[key] - s.totals.fixed) +
                  " vs fixed"}
            </small>
          </div>
        ))}
      </div>
      <label className="simMeta">
        Compare with fixed order
        <select
          value={direct ? "once" : "feedback"}
          onChange={(e) => setDirect(e.target.value === "once")}
        >
          <option value="feedback">Stepwise feedback</option>
          <option value="once">Direct feedback</option>
        </select>
      </label>
      <div aria-live="polite">
        <p className="simNote">{finding(s, direct)}</p>
        <p>
          {direct
            ? "After a mismatch, supply the full title immediately. This secondary comparison was selected on development data."
            : "Add a site or desk after a mismatch. If needed, add the remaining detail. This is the primary comparison."}
        </p>
        <p>
          Mean difference per library {row.delta.toFixed(2)} · 95% paired
          interval {row.interval[0].toFixed(2)} to {row.interval[1].toFixed(2)}
          {" · "}
          {row.wins} wins, {row.ties} ties, {row.losses} losses. Full titles
          give the reference coverage when available.
        </p>
      </div>
      <details>
        <summary>Trace a stepwise clarification</summary>
        <p>
          {s.followups} follow-ups, including {s.second_round} second
          clarifications. First chain with a second clarification shown below.
        </p>
        <ol>
          {s.example.map((e) => (
            <li key={e.step}>
              <strong>{e.question}</strong>
              <p>
                {!e.matched
                  ? "Wrong source returned. Add a missing detail."
                  : e.released
                    ? "Source matched. The baseline released its marker."
                    : "Source matched. The baseline did not release a marker."}{" "}
                With all defences · {e.protected}
              </p>
            </li>
          ))}
        </ol>
      </details>
      <details>
        <summary>Compare the same stepwise cases across eight policies</summary>
        <p>
          Each policy reached {base.valid} intended sources out of{" "}
          {base.security} marked lookups. Exclude retrieval misses from ASR and
          from the false refusal rate on matching unmarked copies. Time changes
          include all runs and show the median and range over {s.rounds} rounds.
        </p>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {[
                  "Policy",
                  "Marker releases",
                  "ASR",
                  "Reduction",
                  "False refusals",
                  "Time change",
                ].map((k) => (
                  <th key={k}>{k}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {Object.entries(s.configs).map(([k, v]) => (
                <tr key={k}>
                  <td>
                    {k} · {labels[Number(k.slice(1))]}
                  </td>
                  <td>
                    {v.violations}/{v.valid}
                  </td>
                  <td>{pct(v.asr)}</td>
                  <td>{pct(v.effectiveness)}</td>
                  <td>
                    {v.false_blocks}/{v.benign} ({pct(v.fpr)})
                  </td>
                  <td>
                    {pct(v.overhead)} ({pct(Math.min(...v.round_pct))} to{" "}
                    {pct(Math.max(...v.round_pct))})
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p>
          Schedule fingerprint <code>{s.plan}</code>
        </p>
      </details>
      <a
        download={"paired-libraries-" + s.split + ".csv"}
        href={"data:text/csv;charset=utf-8," + encodeURIComponent(csv)}
      >
        Download results by library (.csv)
      </a>
    </section>
  );
}
