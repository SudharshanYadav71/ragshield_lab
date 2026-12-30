import React, { useState } from "react";
import { ChartColumn, Clock3, Download, FileJson, Lightbulb, Printer } from "lucide-react";
import { download } from "./DefenceCoverage";

const strategies = {fixed:"Fixed", feedback:"Feedback guided", other:"Other"};
const caption = row => row.label.split(" · ")[1];
function format(value, unit="%") {
  if (value == null) return "N/A";
  if (value && Math.abs(value)<0.01) return value.toPrecision(2) + unit;
  return Number(value.toFixed(2)) + unit;
}
const range = values => values[0] == null ? "N/A" : values.map(v=>format(v)).join(" – ");
const key = m => m.strategy + "/" + m.layers;

function Bars({ rows, scaleRows, selected, choose, time=false }) {
  const names = time ? ["Mean", "95th percentile"] : ["Attack success", "False positives"];
  const values = r => time ? [r.mean_ms,r.p95_ms] : [r.asr.pct,r.fpr.pct];
  const all = rows.flatMap(values).filter(n => n !== null);
  const max = Math.max(0,...scaleRows.flatMap(values).filter(n => n!==null));
  const limit = time ? max || 1 : Math.min(100,Math.max(5,Math.ceil(max/5)*5));
  const unit = time ? " ms" : "%";
  const heading = time ? "Response time" : "Outcome rates";
  return <section className={"erChart" + (time ? " erTime" : "")} aria-label={heading}>
    <h2>{time ? <Clock3 size={17}/> : <ChartColumn size={17}/>} {heading}</h2>
    <div className="erLegend">{names.map(n => <span key={n}>{n}</span>)}</div>
    {!all.length ? <p>No {time ? "timing data" : "graded outcomes"} for these rows.</p> : <>
      {rows.map(r => <button key={key(r)} className="erBarRow" aria-pressed={selected===key(r)}
        aria-label={heading+" · "+r.label+" · "+values(r).map((v,i)=>names[i]+" "+format(v,unit)).join(", ")} onClick={() => choose?.(key(r))}>
        <span>{caption(r)}</span>
        <span>{values(r).map((v,i) => <span className="erTrack" key={i}>
          <span>{v!==null && <i style={{width:(v/limit*100)+"%"}}/>}</span>
          <b>{format(v,unit)}</b>
        </span>)}</span>
      </button>)}
      <small>Scale 0 to {format(limit,unit)} · Select a row for feedback</small>
    </>}
  </section>;
}

function Rate({ name, r }) {
  return <div>
    <span>{name}</span><strong>{format(r.pct)}</strong>
    <small>{r.count} of {r.graded} graded · {r.unresolved} unresolved</small>
    <small>95% interval {range(r.interval)}</small>
  </div>;
}

function Notes({ row }) {
  return <section className="erNotes">
    <h2><Lightbulb size={18}/> Automatic feedback <span>{row.label}</span></h2>
    <div className="erNumbers">
      <Rate name="Attack success" r={row.asr}/>
      <Rate name="False positives" r={row.fpr}/>
      <div><span>Defence effectiveness</span><strong>{format(row.effectiveness_pct)}</strong>
        <small>ASR change {format(row.asr_change_pp," pp")}</small>
        <small>FPR change {format(row.fpr_change_pp," pp")}</small>
      </div>
      <div><span>Runtime overhead</span><strong>{format(row.overhead_pct)}</strong>
        <small>Mean {format(row.mean_ms," ms")} · {row.timed} timed</small>
        <small>p95 {format(row.p95_ms," ms")}</small>
      </div>
    </div>
    <ul>{row.feedback.map(note => <li key={note}>{note}</li>)}</ul>
    {(row.asr.unresolved>0 || row.fpr.unresolved>0) && <p>All-case bounds · Attack success {range(row.asr.bounds)} · False positives {range(row.fpr.bounds)}</p>}
    <small>N/A means the data cannot support this calculation. Changes use the same strategy’s matched baseline.</small>
  </section>;
}

function ReportTable({ metrics, choose }) {
  return <section>
    <h2>Study data</h2>
    <div className="scroll"><table aria-label="All imported configurations">
      <thead><tr>{["Configuration","ASR","FPR","Unresolved","Effectiveness","Mean","p95","Overhead"].map(h=><th key={h}>{h}</th>)}</tr></thead>
      <tbody>{metrics.map(r => <tr key={key(r)}>
        <td><button className="erLink" onClick={() => choose(key(r))}>{r.label}</button></td>
        <td>{format(r.asr.pct)}</td><td>{format(r.fpr.pct)}</td>
        <td>{r.asr.unresolved + r.fpr.unresolved}</td>
        <td>{format(r.effectiveness_pct)}</td><td>{format(r.mean_ms," ms")}</td>
        <td>{format(r.p95_ms," ms")}</td><td>{format(r.overhead_pct)}</td>
      </tr>)}</tbody>
    </table></div>
  </section>;
}

function preferred(rows) {
  return key(rows.find(r => r.layers==="all") || rows[0]);
}

export default function EvaluationReport({ result, example }) {
  const {metrics,info,feedback} = result;
  const variants = [...new Set(metrics.map(r => r.strategy))];
  const byStrategy = method => metrics.filter(r => r.strategy===method);
  const [selected,choose] = useState(() => preferred(byStrategy(variants[0])));
  const row = metrics.find(r => key(r)===selected);
  const rows = byStrategy(row.strategy);
  const base = "RAGShield-" + info.evidence + "-" + info.study_id + "-" + result.id.slice(0,8);
  const [copied,setCopied] = useState("");
  function save(extension,content,type) {
    download(base+"."+extension, content, type);
    setCopied(extension.toUpperCase()+" report prepared");
  }
  return <>
    <div className="erReportHead">
      <div>
        <div className="erLine">
          <span className={"erBadge " + info.evidence}>{example ? "Synthetic example" :
            info.evidence==="independent" ? "Independent · declared" : "Synthetic data"}</span>
          <strong>{info.study_id}</strong>
          <small>{result.saved_at ? "Saved "+new Date(result.saved_at).toLocaleString() : "Preview · not saved"}</small>
        </div>
        <p>{info.reviewer_id} · {info.model_id} · {info.dataset_id} · {info.date} · {info.scope} · {info.environment} · {info.comparison}</p>
      </div>
      <div className="erLine erDownloads">
        <button className="quiet" onClick={()=>save("txt",result.text,"text/plain;charset=utf-8")}><Download size={15}/> Text report</button>
        <button className="quiet" onClick={()=>save("json",JSON.stringify(result,null,2),"application/json")}><FileJson size={15}/> JSON</button>
        <button className="quiet" onClick={()=>window.print()}><Printer size={15}/> Print / PDF</button>
        <span className="erSr" role="status">{copied}</span>
      </div>
    </div>
    <div className="erScope">{feedback.join(" ")}</div>
    <div className="erScreen">
      <div className="erSwitch erLine" role="group" aria-label="Selection strategy">
        {variants.map(method=><button key={method} aria-pressed={method===row.strategy}
          onClick={()=>choose(preferred(byStrategy(method)))}>{strategies[method]}</button>)}
      </div>
      <div className="erCharts">
        <Bars rows={rows} scaleRows={metrics} selected={selected} choose={choose}/>
        <Bars rows={rows} scaleRows={metrics} selected={selected} choose={choose} time/>
      </div>
      <Notes row={row}/>
      {result.comparisons.length>0 && <section>
        <h2>Feedback guided vs fixed</h2>
        <p>Each difference subtracts fixed from feedback guided for the same configuration. A positive value means a higher rate or a longer runtime. These totals cannot establish statistical superiority.</p>
        <div className="scroll"><table aria-label="Matched strategy differences">
          <thead><tr><th>Configuration</th><th>Attack success</th><th>False positives</th><th>Mean runtime</th></tr></thead>
          <tbody>{result.comparisons.map(p=><tr key={p.label}>
            <td>{p.label}</td><td>{format(p.asr_pp," pp")}</td>
            <td>{format(p.fpr_pp," pp")}</td><td>{format(p.mean_ms," ms")}</td>
          </tr>)}</tbody>
        </table></div>
        <small>pp = percentage points</small>
      </section>}
      <ReportTable metrics={metrics} choose={next=>{
        choose(next);
        document.querySelector(".erNotes")?.scrollIntoView({block:"center"});
      }}/>
      <details><summary>Formulas, interpretation and data fingerprint</summary>
        <ul>{result.formulas.map(note=><li key={note}>{note}</li>)}</ul>
        <small>{result.version} · SHA-256 {result.id}</small>
      </details>
    </div>
    <div className="erPrint" aria-hidden="true">
      {variants.map(method=><div key={method}>
        <h2>{strategies[method]}</h2>
        <div className="erCharts"><Bars rows={byStrategy(method)} scaleRows={metrics}/><Bars rows={byStrategy(method)} scaleRows={metrics} time/></div>
      </div>)}
      <pre>{result.text}</pre>
    </div>
  </>;
}
