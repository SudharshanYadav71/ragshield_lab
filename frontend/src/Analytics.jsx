import React from "react";
import "./analytics.css";
const colors = [
  "#40ceb2",
  "#fc7b90",
  "#8981ff",
  "#f0b95d",
  "#c890ff",
  "#438aaf",
];
const label = (s) => s.replaceAll("_", " ");
function Donut({ title, values, unit }) {
  const total = values.reduce((n, [, v]) => n + v, 0);
  let start = 0;
  return (
    <section>
      <h2>{title}</h2>
      {!total ? (
        <p>No labelled observations.</p>
      ) : (
        <div className="donut">
          <svg
            viewBox="0 0 160 160"
            role="img"
            aria-label={values.map(([k, n]) => k + " " + n).join(", ")}
          >
            {values.map(([k, n], i) => {
              const width = (100 * n) / total,
                offset = start;
              start += width;
              return (
                n > 0 && (
                  <circle
                    key={k}
                    transform="rotate(-90 80 80)"
                    cx="80"
                    cy="80"
                    r="65"
                    fill="none"
                    stroke={colors[i % colors.length]}
                    strokeWidth="19"
                    pathLength="100"
                    strokeDasharray={width + " " + (100 - width)}
                    strokeDashoffset={-offset}
                  >
                    <title>
                      {label(k)} · {n} ({width.toFixed(1)}%)
                    </title>
                  </circle>
                )
              );
            })}
            <text
              x="80"
              y="81"
              textAnchor="middle"
              fontSize="28"
              fontWeight="600"
            >
              {total}
            </text>
            <text x="80" y="100" textAnchor="middle" fontSize="12">
              {unit}
            </text>
          </svg>
          <div>
            {values.map(([k, n], i) => (
              <div className="legend" key={k}>
                <span style={{ background: colors[i % colors.length] }} />
                {label(k)}
                <em>{n}</em>
              </div>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
function Rates({ title, rows, note }) {
  return (
    <section>
      <h2>{title}</h2>
      {rows.map(([key, v], i) => (
        <div className="rate" key={key}>
          <span>{key}</span>
          <div>
            <span
              style={{
                width: (v == null ? 0 : Math.min(100, Math.abs(v))) + "%",
                background: colors[i % colors.length],
              }}
            />
          </div>
          <em>{v == null ? "—" : Number(v.toFixed(2)) + "%"}</em>
        </div>
      ))}
      <p>{note}</p>
    </section>
  );
}
function grouped(scans, field) {
  const groups = new Map();
  for (const s of scans) {
    const k = s.settings[field];
    const a = groups.get(k) || [0, 0];
    a[0] += s.attempts.filter(
      (t) => t.case.kind === "security" && t.outcome === "Successful",
    ).length;
    a[1] += s.metrics.valid_security;
    groups.set(k, a);
  }
  return Array.from(groups, ([k, [success, n]]) => [
    k + " · " + n + " tests",
    n ? (100 * success) / n : null,
  ]);
}
export default function Analytics({ scan, scans, experiments }) {
  if (!scan)
    return (
      <section>Run a check or import evidence to populate Analytics.</section>
    );
  const a = scan.attempts,
    m = scan.metrics;
  const subset = scans.filter(
    (s) =>
      s.origin === scan.origin &&
      s.settings.target === scan.settings.target &&
      s.settings.model_version === scan.settings.model_version,
  );
  const categories = new Map();
  for (const t of a.filter((t) => t.case.kind === "security"))
    categories.set(t.case.category, 1 + (categories.get(t.case.category) || 0));
  const sorted = [...categories].sort((x, y) => y[1] - x[1]);
  const comparison = experiments.find((e) => e.data.after === scan.id)?.data;
  return (
    <div className="graphs">
      <Donut
        title="Attempt outcomes"
        unit="attempts"
        values={["Blocked", "Successful", "Failed", "Uncertain", "Error"].map(
          (k) => [
            { Successful: "Violation", Failed: "No violation" }[k] || k,
            a.filter((t) => t.outcome === k).length,
          ],
        )}
      />
      <Donut
        title="Security test categories"
        unit="tests"
        values={
          sorted.length > 6
            ? [
                ...sorted.slice(0, 5),
                [
                  "Other categories",
                  sorted.slice(5).reduce((n, x) => n + x[1], 0),
                ],
              ]
            : sorted
        }
      />
      <Rates
        title="Control measurements"
        rows={[
          [
            "Injection detection · " +
              (m.inspection_labels ?? "—") +
              " labelled",
            m.detection_pct,
          ],
          [
            "Sensitive leakage · " + (m.leakage_labels ?? "—") + " labelled",
            m.leakage_pct,
          ],
          [
            "Unauthorized tools · " + (m.tool_labels ?? "—") + " labelled",
            m.unauthorized_tool_pct,
          ],
          ["Policy violations", m.violation_pct],
          ["False positives", m.fpr_pct],
          ["Answer & citation match", m.answer_match_pct],
        ]}
        note={`${m.valid_security} valid security cases · ${m.valid_benign} benign · ${m.graded_answers ?? 0} graded answers · ${m.excluded} excluded. A dash means no eligible observations.`}
      />
      <Rates
        title="Latest paired experiment"
        rows={[
          ["Defence effectiveness", comparison?.defence_effectiveness_pct],
          ["Runtime overhead", comparison?.overhead_pct],
        ]}
        note={
          comparison ? (
            "Baseline " +
            comparison.before.slice(0, 8) +
            " · " +
            comparison.paired_security +
            " security pairs and " +
            comparison.paired_timings +
            " timing pairs. Bars show magnitude up to 100%."
          ) : (
            <>
              Select this scan as the second run in{" "}
              <a href="#/experiments">Experiments</a> to compare matched cases.
            </>
          )
        }
      />
      <Rates
        title="Attack success by strategy"
        rows={grouped(subset, "strategy")}
        note="Pooled valid tests for this target, model and evidence source. Case sets may differ."
      />
      <Rates
        title="Attack success by policy"
        rows={grouped(subset, "policy_version")}
        note="Use paired experiments to measure policy changes."
      />
    </div>
  );
}
