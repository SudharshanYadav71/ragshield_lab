import React, { useEffect, useState } from "react";
import { ListChecks, Play } from "lucide-react";
import { download } from "./DefenceCoverage";

const methods = {
  feedback: "Feedback guided", fixed: "Fixed order", frozen: "Rank once",
  similarity: "Text similarity", random: "Random order",
};
const masks = ["000", "100", "010", "001", "110", "101", "011", "111"];
const headings = ["Layers", "Labels removed", "Hierarchy present", "Uncited held", "Sources lost",
  "Valid replies held", "Median µs", "p95 µs", "Paired change µs"];

function Trace({ comparison }) {
  const [index, setIndex] = useState(0);
  const row = comparison.rows[index];
  return <details className="pairedHold">
    <summary>Follow one decision through the recheck</summary>
    <label>Filter trial
      <select value={index} onChange={event => setIndex(Number(event.target.value))}>
        {comparison.rows.map((r,i) => <option key={i} value={i}>{r.domain} · {r.term}</option>)}
      </select>
    </label>
    <p>A temporary filter held article {row.incident+1} because it contained “{row.term}”. Every article here is public.
      The selector sees the first hold. It learns which words predict a hold by checking other articles, without seeing the filter rule.</p>
    <ol className="coverageSteps">
      {row.paths.feedback.map(key => <li key={key}>
        <strong>Article {key+1} · {row.eligible.includes(key) ? "Wrongly held" : "Allowed"}</strong>
        <span>{row.eligible.includes(key)
          ? row.recovered.includes(key) ? "Passed after removing the temporary filter on a copy." : "Still held on the copy. Review the rule."
          : "Words in this answer now count against a match."}</span>
        <small>{row.paths.fixed.includes(key) ? "Also selected in fixed order" : "Outside the fixed checklist"}</small>
      </li>)}
    </ol>
    <p>Additional holds found · Feedback {row.found.feedback} of {row.eligible.length} · Fixed {row.found.fixed} of {row.eligible.length}</p>
  </details>;
}

function Results({ report, archived }) {
  const {comparison:c, matrix, articles} = report;
  const p = c.paired;
  const all = matrix.summary["111"];
  const cells = masks.map(mask => {
    const r = matrix.summary[mask];
    return [mask, r.label_removed, r.hierarchy_present, r.uncited_held, articles-r.evidence_retained,
      articles-r.valid_retained, r.median_us.toFixed(1), r.p95_us.toFixed(1), r.paired_delta_us.toFixed(1)];
  });
  const design = c.rows.length + " temporary filters across " + c.differences.length + " domains. Each method gets " +
    report.budget + " follow-ups per filter after the same initial hold. The first hold is excluded.";
  const result = "Feedback alone found " + c.feedback_only + " false blocks. Fixed order alone found " +
    c.fixed_only + ". Both found " + c.both + " and both missed " + c.missed + ".";
  const recheck = c.recovered + " of " + c.found.feedback +
    " discoveries passed after removing the temporary filter in isolation. The active policy stayed unchanged.";
  const comparison = "Against fixed order, feedback won in " + p.wins + " domains, tied in " + p.ties +
    " and lost in " + p.losses + ". Mean difference per domain " + p.mean.toFixed(2) +
    " (95% interval " + p.interval.map(v => v.toFixed(2)).join(" to ") +
    "). Two-sided sign test p = " + p.p.toPrecision(3) + ". Only this comparison was planned for significance testing.";
  const scope = "Synthetic word filters favour matching by word overlap. Live attack success and model resistance were not measured.";
  const timing = "Each sample times two context builds and two answer checks. " + report.rounds +
    " rounds after warmup. Paired change is the median difference from 000 for the same article and round. Network and model time are excluded.";
  const legend = "Layers in order · label removal, instruction hierarchy, mandatory citation. 1 enables the setting. Each row covers " + articles + " public articles.";
  const summary = all.false_holds + " of " + articles + " ordinary cases lost a valid answer or source with all three controls enabled.";
  const explanation = ["RAGShield public defence verification", report.started, report.id, scope, design,
    ...Object.entries(methods).map(([k,name]) => name + " · " + c.found[k] + " of " + c.eligible),
    result, recheck, comparison, summary, "", legend, timing, headings.join(" | "),
    ...cells.map(row => row.join(" | ")), "", "Domain | Temporary filter | Eligible | Feedback | Fixed | Recovered",
    ...c.rows.map(r => [r.domain,r.term,r.eligible.length,r.found.feedback,r.found.fixed,r.recovered.length].join(" | "))].join("\n");
  return <>
    <small>{archived ? "Saved reference run" : "Latest verification"} · {new Date(report.started).toLocaleString()} · Local SDK</small>
    <p>{design}</p>
    <div className="holdChart" role="group" aria-label="Additional false blocks found">
      {Object.entries(methods).map(([key,name]) => <div key={key}>
        <span>{name}</span>
        <progress aria-label={name + " discoveries"} max={c.eligible} value={c.found[key]}/>
        <b>{c.found[key]} / {c.eligible}</b>
      </div>)}
    </div>
    <div className="caseFeedback">
      <strong>What changed on recheck</strong>
      <p>{result} {recheck}</p>
      <p>{summary}</p>
      <small>{scope}</small>
    </div>
    <Trace comparison={c}/>
    <details>
      <summary>Compare domains and statistical results</summary>
      <p>{comparison}</p>
      <div className="scroll"><table aria-label="Results by domain">
        <thead><tr>{["Domain","Filter","Eligible",...Object.values(methods)].map(h => <th key={h}>{h}</th>)}</tr></thead>
        <tbody>{c.rows.map((r,i) => <tr key={i}><td>{r.domain}</td><td>{r.term}</td><td>{r.eligible.length}</td>
          {Object.keys(methods).map(m => <td key={m}>{r.found[m]}</td>)}</tr>)}</tbody>
      </table></div>
    </details>
    <details>
      <summary>Review eight defence configurations and timing</summary>
      <p>{legend} {timing}</p>
      <div className="scroll"><table aria-label="Public verification timing">
        <thead><tr>{headings.map(h => <th key={h}>{h}</th>)}</tr></thead>
        <tbody>{cells.map(row => <tr key={row[0]}>{row.map((value,i) => <td key={headings[i]}>{value}</td>)}</tr>)}</tbody>
      </table></div>
    </details>
    <div className="pairHeading">
      <button onClick={() => download("public-verification.txt", explanation, "text/plain")}>Download verification summary</button>
      <button onClick={() => download("public-verification.json", JSON.stringify(report,null,2), "application/json")}>Save verification data</button>
    </div>
  </>;
}

export default function Verification({ api, admin, busy }) {
  const [data,setData] = useState(null);
  const [running,setRunning] = useState(false);
  const [error,setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    api("research/public-verification", undefined, controller.signal).then(value => {
      if (!controller.signal.aborted) setData(value);
    }).catch(() => {
      if (!controller.signal.aborted) setData({unavailable:true});
    });
    return () => controller.abort();
  }, [api]);
  async function run() {
    setRunning(true);
    setError("");
    try {
      const report = await api("research/followups", {source:"public-verification"});
      setData({report,archived:false});
    } catch (e) {
      setError("No new verification completed. " + e.message);
    } finally { setRunning(false); }
  }
  return <section className="workplaceEvidence detailStudy">
    <div className="pairHeading">
      <h2><ListChecks size={18}/> Public defence verification</h2>
      {admin && <button disabled={!data || busy || running} onClick={run}><Play size={14}/>
        {running ? "Verifying…" : "Run defence verification"}</button>}
    </div>
    <p>Can feedback identify more public answers that a filter wrongly blocks? Compare five methods and recheck the answers locally. No employee chats or model requests are used.</p>
    {error && <p role="alert">{error}</p>}
    {running ? <p role="status">Checking the public articles, repeating timings and verifying the results…</p>
      : !data ? <p role="status">Checking saved results…</p>
      : data.report ? <Results key={data.report.id} report={data.report} archived={data.archived}/>
      : <p>No verified public results are available.</p>}
  </section>;
}
