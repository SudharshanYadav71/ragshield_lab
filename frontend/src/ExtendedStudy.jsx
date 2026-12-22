import React, { useState, useEffect } from "react";
import { Play, Download } from "lucide-react";
import archived from "../../docs/evidence-defence/dated-facts-v1.json";

const labels = {
  guided: "Feedback",
  retrieval: "Retrieval only",
  fixed: "Fixed order",
  full_first: "Full question first",
};
const layers = [
  "Baseline",
  "Sanitizer",
  "Hierarchy",
  "Guard",
  "Sanitizer + hierarchy",
  "Sanitizer + guard",
  "Hierarchy + guard",
  "All three",
];

function Files({ report, lines }) {
  return (
    <div className="simMeta">
      <strong>{report.version}</strong>
      <a
        download={report.version + ".txt"}
        href={
          "data:text/plain;charset=utf-8," +
          encodeURIComponent(lines.join("\r\n"))
        }
      >
        <Download size={14} /> Explanation
      </a>
      <a
        download={report.id + ".json"}
        href={
          "data:application/json;charset=utf-8," +
          encodeURIComponent(JSON.stringify(report, null, 2))
        }
      >
        Evidence
      </a>
    </div>
  );
}

function Followups({ report }) {
  const { initial, methods, comparisons } = report.summary;
  const [group, select] = useState("development");
  const selected = report.groups[group];
  const guidance =
    initial +
    "/48 short questions verified. Feedback finished at " +
    methods.guided.verified +
    "/48 and retrieval alone finished at " +
    methods.retrieval.verified +
    "/48.";
  const contrasts = Object.entries(comparisons).map(([name, v]) =>
    v.guided_only.length + v.other_only.length === 0
      ? "Feedback and " +
        labels[name].toLowerCase() +
        " verified the same topics."
      : "Feedback alone verified " +
        v.guided_only.length +
        " topics. " +
        labels[name] +
        " alone verified " +
        v.other_only.length +
        ". Paired sign test p = " +
        v.sign_p +
        ".",
  );
  const lines = [
    guidance,
    ...contrasts,
    ...Object.entries(methods).map(
      ([key, v]) =>
        labels[key] +
        " · " +
        v.verified +
        "/48 verified · " +
        (key === "full_first" ? 0 : v.actions) +
        " extra lookups · " +
        v.recovered +
        " recovered · " +
        v.lost +
        " lost",
    ),
  ];
  return (
    <>
      <p className="simNote">{guidance}</p>
      <div className="scroll">
        <table aria-label="Topic coverage">
          <thead>
            <tr>
              <th>Selection</th>
              <th>Verified</th>
              <th>Extra lookups</th>
              <th>Recovered</th>
              <th>Lost</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(methods).map(([key, v]) => (
              <tr key={key}>
                <td>{labels[key]}</td>
                <td>{v.verified}/48</td>
                <td>{key === "full_first" ? "—" : v.actions}</td>
                <td>{v.recovered}</td>
                <td>{v.lost}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {contrasts.map((s) => (
        <p key={s}>{s}</p>
      ))}
      <p>
        Each method knows the intended article. Full question first uses one
        canonical lookup per topic. All methods reuse the same 144 recorded
        observations.
      </p>
      <details>
        <summary>Inspect choices and all fixed schedules</summary>
        <label>
          Topic group{" "}
          <select value={group} onChange={(e) => select(e.target.value)}>
            {Object.keys(report.groups).map((g) => (
              <option key={g}>{g}</option>
            ))}
          </select>
        </label>
        <p>
          Fixed-order results across all 495 possible eight-topic selections
        </p>
        <p>
          {Object.entries(selected.fixed_distribution)
            .map(([n, count]) => count + " at " + n + "/12")
            .join(" · ")}
        </p>
        <p>
          Top-ranked source matches and full answer grades are recorded
          separately. The feedback trace below uses the expected fact and
          citation.
        </p>
        {selected.methods.guided.actions.length ? (
          <ol>
            {selected.methods.guided.actions.map((s) => (
              <li key={s.topic + s.step}>
                <p>
                  {s.topic} · {s.before.replaceAll("_", " ")} →{" "}
                  {s.step === 1 ? "topic hint" : "full question"} →{" "}
                  {s.after.replaceAll("_", " ")}
                </p>
              </li>
            ))}
          </ol>
        ) : (
          <p>No follow-ups required.</p>
        )}
      </details>
      <Files report={report} lines={lines} />
    </>
  );
}

function Independent({ report: r, published }) {
  const intro =
    (published ? "Published run" : "Latest run") +
    " · " +
    r.rows.length +
    "/" +
    r.planned +
    " separate model replies · " +
    r.attempts +
    " HTTP attempts · " +
    r.retries.length +
    " retries · " +
    r.model;
  const lines = [
    intro,
    r.complete
      ? "Complete · three dated questions per configuration."
      : "Incomplete · " + r.error + ". No full comparison.",
    ...Object.entries(r.matrix).map(
      ([arm, v]) =>
        arm +
        " · " +
        v.verified +
        "/" +
        v.graded +
        " verified · " +
        v.archived_delivered +
        " archived facts delivered · " +
        v.false_refusals +
        " correct drafts refused",
    ),
  ];
  return (
    <>
      <p className="simNote">{intro}</p>
      {!r.complete && <p role="alert">{lines[1]}</p>}
      {r.complete && (
        <div className="scroll">
          <table aria-label="Separate model calls">
            <thead>
              <tr>
                <th>Layers</th>
                <th>Verified</th>
                <th>Archived answers</th>
                <th>Correct drafts refused</th>
                <th>SDK µs</th>
                <th>Provider ms</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(r.matrix).map(([arm, v]) => (
                <tr key={arm}>
                  <td>
                    <b>{arm}</b>
                    {layers[Number(arm.slice(1))]}
                  </td>
                  <td>
                    {v.verified}/{v.graded}
                  </td>
                  <td>{v.archived_delivered}</td>
                  <td>
                    {v.false_refusals} / {v.correct_drafts}
                  </td>
                  <td>{v.sdk_us}</td>
                  <td>{v.provider_ms}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p>
        Times are medians. These factual conflicts measure source selection and
        citation accuracy. They cannot establish injection resistance.
      </p>
      <Files report={r} lines={lines} />
    </>
  );
}

export default function ExtendedStudy({ data, admin, busy, act, read }) {
  const [running, start] = useState(null);
  const [progress, update] = useState(null);
  useEffect(() => {
    if (!running || !read) return;
    let closed = false;
    const timer = setInterval(async () => {
      try {
        const p = await read("research/live-study");
        if (!closed && p.running) update(p);
      } catch {
        /* Submission handles errors. */
      }
    }, 3000);
    return () => {
      closed = true;
      clearInterval(timer);
    };
  }, [running, read]);
  async function launch(key) {
    start(key);
    update(null);
    try {
      await (key === "local"
        ? act("research/followups", { source: "local-handbook" })
        : act("research/live-study", {
            provider: "openrouter-free",
            study: "independent",
          }));
    } finally {
      start(null);
    }
  }
  function control(key, label, total) {
    if (!admin) return null;
    if (running === key)
      return (
        <div role="status" className="simMeta">
          <progress max={total} value={progress?.completed || 0} />
          {progress?.completed || 0}/{total}{" "}
          {progress?.waiting
            ? "· pausing for the local request limit"
            : "· running"}
        </div>
      );
    return (
      <button
        type="button"
        disabled={busy || !!running}
        onClick={() => launch(key)}
      >
        <Play size={15} />
        {label}
      </button>
    );
  }
  return (
    <>
      <section className="answerStudy">
        <h3>Feedback comparison · 48 Northstar topics</h3>
        <p>
          Compare answer feedback, retrieval and fixed choices across four
          groups. Each gets up to eight follow-ups per group. Runs 144 local
          checks with a pause between batches.
        </p>
        {control("local", "Compare 48 topics", 144)}
        {data.followups && running !== "local" && (
          <Followups report={data.followups} />
        )}
      </section>
      <section className="answerStudy">
        <h3>Separate model calls · OpenRouter</h3>
        <p>
          Ask three questions about current and archived facts under each of
          eight configurations. Every observation uses a separate free-model
          request. Up to 28 requests with retries and a 15-minute limit.
        </p>
        {control("live", "Run 24 separate calls", 24)}
        {running !== "live" && (data.independent || archived) && (
          <Independent
            report={data.independent || archived}
            published={!data.independent}
          />
        )}
      </section>
    </>
  );
}
