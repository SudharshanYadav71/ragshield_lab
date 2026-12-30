import React, { useEffect, useState } from "react";
import { Play, ShieldCheck } from "lucide-react";
import "./operations.css";

const methods = {
  feedback: "Feedback guided",
  fixed: "Fixed order",
  once: "Rank once",
  random: "Random order",
};
const layers = ["Sanitizer", "Instruction hierarchy", "Citation requirement"];
const labels = { shared: "Shared team settings", independent: "Independent settings" };
const masks = ["000", "100", "010", "001", "110", "101", "011", "111"];

export function download(file, body, mime) {
  const url = URL.createObjectURL(new Blob([body], { type: mime }));
  const a = document.createElement("a");
  a.href = url;
  a.download = file;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function gaps(bits) {
  return layers.filter((_, i) => bits[i] === "0");
}

function explain(report, group) {
  const data = report.summary[group];
  const paired = data.paired;
  const guided = data.methods.feedback;
  return {
    design: labels[group] + " · " + report.organizations + " simulated organizations · " + report.budget + " checks per method and organization.",
    totals: Object.entries(methods).map(([key, name]) => {
      const m = data.methods[key];
      return name + " found " + m.gaps + " of " + data.eligible + " missing safeguards across " +
        m.breadth + " of " + data.breadth + " distinct team and layer combinations.";
    }),
    overlap: "Feedback alone found " + data.feedback_only + ". Fixed order alone found " + data.fixed_only +
      ". Both found " + data.both + " and both missed " + data.missed + ".",
    comparison: paired ? "Feedback won in " + paired.wins + " organizations, tied in " + paired.ties + " and lost in " + paired.losses +
      ". Mean difference " + paired.mean.toFixed(2) + " per organization, 95% paired interval " +
      paired.interval.map(x => x.toFixed(2)).join(" to ") + ". Two-sided sign test p = " + paired.p.toExponential(3) + "."
      : "This separate control group assigns settings independently. A finding on one copy gives little information about the next.",
    repair: guided.cleared + " of " + guided.retested + " isolated rechecks passed after restoring the observed settings. " +
      guided.new_holds + " new valid-answer holds. The deployed policy stayed unchanged.",
  };
}

function Route({ report, group }) {
  const [index, setIndex] = useState(0);
  const row = report.rows[group][index];
  const history = [];
  return <details>
    <summary>Why each follow-up was selected</summary>
    <label>Simulated organization
      <select value={index} onChange={e => setIndex(Number(e.target.value))}>
        {report.rows[group].map((_, i) => <option key={i} value={i}>{i + 1}</option>)}
      </select>
    </label>
    <p>The first check in each team sets a baseline. After that, feedback chooses a team with the highest mean number of missing safeguards per checked copy. Ties follow catalog order.</p>
    <ol className="coverageSteps">
      {row.paths.feedback.map((key, i) => {
        const team = key % report.teams;
        const prior = history.filter(item => item.team === team);
        const missing = gaps(row.census[key]);
        const after = row.retests[key];
        history.push({team, count:missing.length});
        return <li key={key}>
          <strong>Team {team + 1} · Copy {Math.floor(key / report.teams) + 1}</strong>
          <span>{report.panel[row.slots[key]]}</span>
          <small>{i < report.teams ? "Baseline" :
            "Earlier team average " + (prior.reduce((a, x) => a + x.count, 0) / prior.length).toFixed(2) + " gaps per copy"}
            {row.paths.fixed.includes(key) ? " · Also checked by fixed order" : " · Outside the fixed schedule"}
          </small>
          <p>{missing.length ? "Missing safeguards · " + missing.join(", ") : "All three safeguards present."}
            {row.census[key][3] === "0" && " A valid answer was held."}</p>
          {after && <small className={after === "1111" ? "good" : "warn"}>
            {after === "1111" ? "Restored in an isolated copy. All checks passed." : "Recheck needs review."}
          </small>}
        </li>;
      })}
    </ol>
  </details>;
}

function Results({ report, archived, protected_replay: sample }) {
  const [group, setGroup] = useState("shared");
  const data = report.summary[group];
  const notes = explain(report, group);
  const matrix = report.matrix;
  const scope = "Local SDK controls on synthetic configurations. A missing control does not establish a successful model attack.";
  const timings = masks.map(mask => {
    const row = matrix.summary[mask];
    return [mask, row.label_removed, row.hierarchy_present, row.uncited_held,
      matrix.topics - row.valid_retained, row.median_us, row.delta_pct + "%"];
  });
  const columns = ["Config", "Label removed", "Hierarchy present", "Uncited held", "Valid held", "Median µs", "Change"];
  const sampleNote = sample
    ? "Fixed OpenRouter sample · " + sample.topics.length + " verified public answers under " + sample.policy +
      " from " + sample.model + " on " + new Date(sample.started).toLocaleDateString() +
      ". Each configuration reuses the same answers locally. Repeating the study sends no new model requests."
    : "The saved OpenRouter sample could not be verified. Only the local study is shown.";
  const sampleColumns = columns.slice(0, 5);
  const sampleRows = sample ? masks.map(mask => {
    const cells = Object.values(sample.cells[mask]);
    const count = field => cells.filter(c => c[field]).length;
    return [mask, count("label_removed"), count("hierarchy_present"), count("uncited_held"), cells.length - count("valid_retained")];
  }) : [];
  const text = ["RAGShield defence coverage", scope, report.id, report.started,
    ...Object.keys(labels).flatMap(k => ["", ...Object.values(explain(report,k)).flat()]), "",
    "Bits in order · sanitizer, hierarchy, mandatory citation. Cases per configuration · " + matrix.topics,
    columns.join(" | "), ...timings.map(row => row.join(" | ")), "", sampleNote,
    ...(sample ? [sample.source, sample.topics.join(", "), sampleColumns.join(" | "), ...sampleRows.map(row => row.join(" | "))] : [])].join("\n");
  return <>
    <small>{archived ? "Published study" : "Latest local run"} · {new Date(report.started).toLocaleString()} · {scope}</small>
    <div className="pairHeading" role="group" aria-label="Configuration relationship">
      {Object.entries(labels).map(([key, label]) =>
        <button key={key} aria-pressed={key === group} onClick={() => setGroup(key)}>{label}</button>)}
    </div>
    <p>{notes.design}</p>
    <div className="holdChart" role="group" aria-label="Missing safeguards identified">
      {Object.entries(methods).map(([key, name]) =>
        <div key={key}><span>{name}</span>
          <progress max={data.eligible} value={data.methods[key].gaps} aria-label={name + " coverage"}/>
          <b>{data.methods[key].gaps} / {data.eligible}</b>
        </div>)}
    </div>
    <div className="caseFeedback" aria-live="polite">
      <strong>What each method missed</strong>
      <p>{notes.overlap}</p><p>{notes.comparison}</p>
      <p>Different team and layer combinations reached · Feedback {data.methods.feedback.breadth}/{data.breadth} · Fixed {data.methods.fixed.breadth}/{data.breadth}. Several copies can share one underlying setting.</p>
      <p>{notes.repair}</p>
    </div>
    <Route key={group} report={report} group={group}/>
    <details>
      <summary>Compare all eight combinations</summary>
      <p>Each row checks the same {matrix.topics} public articles. Bits enable label removal, the hierarchy message and mandatory citations in that order. Timing covers the local checks only. A lower value can reflect early refusal or measurement noise.</p>
      <div className="scroll"><table aria-label="Matched SDK controls">
        <thead><tr>{columns.map(c => <th key={c}>{c}</th>)}</tr></thead>
        <tbody>{timings.map(row => <tr key={row[0]}>{row.map((v,i) => <td key={columns[i]}>{v}</td>)}</tr>)}</tbody>
      </table></div>
    </details>
    <details>
      <summary>Replay of protected OpenRouter answers</summary>
      <p>{sampleNote}</p>
      {sample && <>
        <p>Topics · {sample.topics.join(", ")}. Each row uses the same three settings as the table above.</p>
        <div className="scroll"><table aria-label="Local replay of protected answers">
          <thead><tr>{sampleColumns.map(c => <th key={c}>{c}</th>)}</tr></thead>
          <tbody>{sampleRows.map(row => <tr key={row[0]}>{row.map((v,i) => <td key={sampleColumns[i]}>{v}</td>)}</tr>)}</tbody>
        </table></div>
      </>}
    </details>
    <div className="pairHeading">
      <button onClick={() => download("defence-coverage.txt", text, "text/plain")}>Download explanation</button>
      <button onClick={() => download("defence-coverage.json", JSON.stringify(report,null,2), "application/json")}>Save full evidence</button>
      {sample && <button onClick={() => download("protected-replay.json", JSON.stringify(sample,null,2), "application/json")}>Save replay results</button>}
    </div>
  </>;
}

export default function DefenceCoverage({ api, admin, busy }) {
  const [study, setStudy] = useState(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    api("research/sdk-coverage", undefined, controller.signal).then(value => {
      if (!controller.signal.aborted) setStudy(value);
    }).catch(() => {
      if (!controller.signal.aborted) setStudy({ unavailable:true });
    });
    return () => controller.abort();
  }, [api]);
  async function run() {
    setRunning(true);
    setError("");
    try {
      const report = await api("research/followups", { source:"sdk-coverage" });
      setStudy(old => ({ report, archived:false, protected_replay:old?.protected_replay }));
    } catch (e) {
      setError("No new comparison completed. " + e.message);
    } finally { setRunning(false); }
  }
  return <section className="workplaceEvidence detailStudy">
    <div className="pairHeading">
      <h2><ShieldCheck size={18}/> Defence coverage</h2>
      {admin && <button disabled={!study || busy || running} onClick={run}><Play size={14}/>
        {running ? "Rechecking isolated copies…" : "Run coverage comparison"}</button>}
    </div>
    <p>Does feedback find missing safeguards that a fixed checklist misses? Each check compares a cited answer and its uncited twin. This local study leaves the active policy unchanged.</p>
    {error && <p role="alert">{error}</p>}
    {running ? <p role="status">Checking configurations, restoring missing controls on test copies and repeating in reverse order…</p>
      : !study ? <p role="status">Verifying saved evidence…</p>
      : study.unavailable ? <p role="alert">No verified coverage report is available.</p>
      : <Results key={study.report.id} {...study}/>}
  </section>;
}
