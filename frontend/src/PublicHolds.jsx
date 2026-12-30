import React, { useState } from "react";
import { Play, ShieldCheck } from "lucide-react";
import "./operations.css";

const labels = { feedback: "Feedback guided", static: "Rank once", fixed: "Fixed order" };
const pct = n => n == null ? "No additional holds" : n + "%";

function download(file, text, type) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const link = document.createElement("a");
  link.href = url;
  link.download = file;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function Comparison({ summary, report, group }) {
  const { methods, eligible, versus, timing } = summary;
  const [step, setStep] = useState(report.budget);
  const n = methods.feedback.by_step[step - 1];
  const x = versus.fixed;
  const explanation = [
    "RAGShield public answer check",
    group === "primary" ? "Primary settings" : "Additional settings",
    "Study " + report.id,
    "The public handbook passed all " + report.topics + " baseline checks. Isolated policy copies each added one overly broad term.",
    "The comparison excludes the first known false block in each setting.",
    "Each method had " + report.budget + " more checks per incident, " + summary.checks_per_method + " in total.",
    ...Object.entries(labels).map(([key, label]) =>
      label + " found " + methods[key].found + " of " + eligible + " additional false blocks and missed " + methods[key].missed + "."),
    "Against fixed order, feedback found more in " + x.guided_only.length + " settings, tied in " + x.ties.length + " and found fewer in " + x.other_only.length + ".",
    "The simulated policies held " + summary.false_positive_pct + "% of all public answers including the starting incidents.",
    "Median time change across local paired runs was " + timing.median_pct + "%.",
    "These settings share synthetic articles. This measures overblocking on ordinary answers. It does not measure attack prevention or production accuracy.",
  ].join("\n");
  return <>
    <div className="serviceStats">
      <div><span>Baseline verified</span><strong>{report.topics}/{report.topics}</strong></div>
      <div><span>Isolated settings</span><strong>{summary.settings}</strong></div>
      <div><span>Additional false blocks</span><strong>{eligible}</strong></div>
      <div><span>Found using feedback</span><strong>{pct(methods.feedback.recall_pct)}</strong></div>
    </div>
    <label className="holdBudget">Checks per incident
      <input type="range" min="1" max={report.budget} value={step} onChange={e=>setStep(Number(e.target.value))}/>
      <output>{step} / {report.budget}</output>
    </label>
    <div className="holdChart" aria-label="Additional false blocks identified" role="group">
      {Object.entries(labels).map(([key, label])=>{
        const found = methods[key].by_step[step-1];
        return <div key={key}><span>{label}</span>
          <progress value={found} max={eligible || 1} aria-label={label}/>
          <b>{found} / {eligible}</b>
        </div>;
      })}
    </div>
    <p aria-live="polite">After {step} {step===1?"check":"checks"} per incident, feedback found {n} additional false blocks and missed {eligible - n}. The starting incidents are excluded.</p>
    <details>
      <summary>Review all {report.budget} checks per incident and runtime</summary>
      <p>The feedback method updates the order after each result. Rank once uses only the starting incident. Fixed order follows a predefined list. Each method made {summary.checks_per_method} checks.</p>
      <div className="pairTable"><table><thead><tr><th>Feedback compared with</th><th>More</th><th>Tied</th><th>Fewer</th><th>Paired p</th></tr></thead>
        <tbody>{["fixed","static"].map(k=>{
          const v = versus[k];
          return <tr key={k}><td>{labels[k]}</td><td>{v.guided_only.length}</td><td>{v.ties.length}</td><td>{v.other_only.length}</td><td>{v.sign_p == null ? "No differences" : Number(v.sign_p.toPrecision(4))}</td></tr>;
        })}</tbody>
      </table></div>
      <p>Counts are settings. The same articles recur across settings, so sign tests are descriptive. Among all public answers, including starting incidents, the simulated filters held {summary.false_positive_pct}%.</p>
      <p>Median local time per answer went from {timing.base_us} to {timing.trial_us} µs. Median paired change was {timing.median_pct}% with a range of {timing.range_pct.join("% to ")}%. These timings exclude retrieval and provider calls.</p>
    </details>
    <div className="pairHeading" role="group" aria-label="Export results">
      <button onClick={()=>download("public-holds-"+group+".txt",explanation,"text/plain")}>Download explanation</button>
      <button onClick={()=>download("public-holds.json",JSON.stringify(report,null,2),"application/json")}>Full evidence</button>
    </div>
  </>;
}

function Example({ terms, report, names }) {
  const [term, setTerm] = useState(terms[0]);
  const [method, setMethod] = useState("feedback");
  const row = report.rows[term];
  const path = row.paths[method];
  return <details className="pairExample">
    <summary>Inspect a simulated policy decision</summary>
    <div className="pairAnswers">
      <label>Extra filter word<select value={term} onChange={e=>setTerm(e.target.value)}>
        {terms.map(t=><option key={t}>{t}</option>)}
      </select></label>
      <label>Selection method<select value={method} onChange={e=>setMethod(e.target.value)}>
        {Object.entries(labels).map(([k, label])=><option key={k} value={k}>{label}</option>)}
      </select></label>
    </div>
    {!row.incident ? <p>No public answer was held. No follow-ups ran.</p> : <>
      <div className="caseFeedback">
        <strong>Starting incident · {names[row.incident]}</strong>
        <p>The output guard held a verified public quotation after “{term}” was added to the filter. {path.filter(([,held])=>held).length} of {path.length} follow-ups also stopped.</p>
        <p>Review the scope of this filter with an administrator. No active policy changed.</p>
      </div>
      <ol>{path.map(([key,held])=><li key={key}>{names[key]} · <span className={held?"warn":"good"}>{held?"False block":"Verified"}</span></li>)}</ol>
      <small>The selector sees only public article wording and previous results. The extra filter word is hidden during selection.</small>
    </>}
  </details>;
}

export default function PublicHolds({ study, admin, busy, act }) {
  const [group, setGroup] = useState("primary");
  const [running, setRunning] = useState(false);
  async function run(){
    setRunning(true);
    try { await act("research/followups",{source:"public-holds"}); }
    finally { setRunning(false); }
  }
  return <section className="workplaceEvidence detailStudy">
    <div className="pairHeading">
      <h2><ShieldCheck size={18}/> Public answer checks</h2>
      {admin && <button disabled={busy || running} onClick={run}><Play size={14}/>{running ? "Comparing…" : "Compare false blocks"}</button>}
    </div>
    <p>Can feedback find other public answers blocked by an overly broad filter? This local comparison uses synthetic handbook articles and isolated copies of policy v2. It makes no model calls and leaves live settings unchanged.</p>
    {running && <p role="status">Checking each quotation twice and comparing three selection methods…</p>}
    {study.unavailable ? <p role="alert">The saved comparison could not be verified.</p> : <>
      <small>{study.archived ? "Published study" : "Latest local run"} · {new Date(study.report.started).toLocaleString()} · Measures false blocks on ordinary answers only</small>
      <div role="group" className="pairHeading" aria-label="Study settings">
        {["primary","additional"].map(k=><button key={k} aria-pressed={group===k} onClick={()=>setGroup(k)}>{k==="primary"?"Primary settings":"Additional settings"}</button>)}
      </div>
      <Comparison key={group} group={group} summary={study.report.summary[group]} report={study.report}/>
      <Example key={group+"-examples"} terms={study.groups[group]} names={study.names} report={study.report}/>
    </>}
  </section>;
}
