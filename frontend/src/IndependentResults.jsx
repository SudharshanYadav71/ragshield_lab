import React, { useEffect, useRef, useState } from "react";
import { Download, FileCheck, FileUp, History, Save, X } from "lucide-react";
import { download } from "./DefenceCoverage";
import EvaluationReport from "./EvaluationReport";
import { csvTemplate, options, readEvaluation } from "./evaluationFile";
import "./evaluations.css";

const base = "research/evaluations";

function Instructions({ sample }) {
  const saveTemplate = format => {
    const csv = format === "csv";
    download("RAGShield-synthetic-template." + format,
      csv ? csvTemplate(sample.rows) : JSON.stringify(sample.rows, null, 2),
      csv ? "text/csv;charset=utf-8" : "application/json");
  };
  return <details className="erInstructions">
    <summary>Templates and field guide</summary>
    <div className="erLine">
      {["csv","json"].map(type => <button key={type} className="quiet" disabled={!sample} onClick={() => saveTemplate(type)}>
        <Download size={15}/> {type.toUpperCase()} template
      </button>)}
    </div>
    <p>The templates contain fictional numbers. Replace the example rows with your own counts for one study.
      Use up to 27 rows, one per strategy and configuration. Keep all columns. JSON uses an array of rows.</p>
    <ul>
      <li>Use anonymous codes such as STUDY-001, LAB-01, MODEL-01 and SET-01 and an evaluation date in YYYY-MM-DD format.</li>
      <li>Keep the same study, reviewer, model, dataset, date, evidence, environment, scope and comparison in every row.</li>
      <li>Choose <b>matched</b> only if the same cases and grading rules apply across all rows. Otherwise use <b>unpaired</b>.</li>
      <li>Include unresolved cases in each total. Successful counts and false blocks include graded cases only.</li>
      <li>Use milliseconds. Without timing data, enter 0 for timed and leave latency fields blank in CSV or null in JSON.</li>
      <li>Use <b>independent</b> only for an outside evaluator’s own measurements. Keep all example data marked <b>synthetic</b>.</li>
    </ul>
    <dl>{Object.entries(options).map(([key,values]) =>
      <div key={key}><dt>{key}</dt><dd>{values.join(" · ")}</dd></div>)}</dl>
  </details>;
}

export default function IndependentResults({ api, admin, onSaved }) {
  const fileInput = useRef(null);
  const [sample,setSample] = useState(null);
  const [history,setHistory] = useState({items:[],next:null});
  const [current,setCurrent] = useState(null);
  const [pending,setPending] = useState(true);
  const [confirmed,setConfirmed] = useState(false);
  const [error,setError] = useState("");
  const [message,setMessage] = useState("");
  const active = useRef(null);

  useEffect(() => {
    const controller = new AbortController();
    active.current = controller;
    const read = path => api(path,undefined,controller.signal);
    async function start() {
      const [demo,saved] = await Promise.allSettled([read(base+"/example"),read(base)]);
      if (controller.signal.aborted) return;
      if (demo.status==="fulfilled") setSample(demo.value);
      if (saved.status==="fulfilled") setHistory(saved.value);
      try {
        if (saved.status==="rejected") throw Error("Could not load saved studies. Refresh to retry.");
        const item = saved.value.items[0];
        if (item) {
          const report = await read(base+"/"+item.event);
          if (!controller.signal.aborted) setCurrent({report,kind:"saved",event:item.event});
        } else if (demo.status==="fulfilled") {
          setCurrent({report:demo.value,kind:"example"});
        }
        if (demo.status==="rejected") throw Error("Templates are unavailable. Refresh to retry.");
      } catch (e) {
        if (!controller.signal.aborted) setError(e.message);
      } finally { if (!controller.signal.aborted) setPending(false); }
    }
    start();
    return () => controller.abort();
  },[api]);

  function show(next) {
    setCurrent(next);
    setConfirmed(false);
    setMessage("");
    setError("");
  }
  async function request(task) {
    const signal = active.current.signal;
    setPending(true);
    setError("");
    setMessage("");
    try { await task(signal); }
    catch (e) { if (!signal.aborted) setError(e.message); }
    finally { if (!signal.aborted) setPending(false); }
  }
  function open(value) {
    if (value==="example") return show({report:sample,kind:"example"});
    request(async signal => {
      const report = await api(base+"/"+value,undefined,signal);
      show({report,kind:"saved",event:Number(value)});
    });
  }
  function previewFile(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    show(null);
    request(async signal => {
      const rows = await readEvaluation(file);
      if (signal.aborted) return;
      const report = await api(base+"/preview",{rows},signal);
      show({report,kind:"preview"});
    });
  }
  function save() {
    const {id,rows} = current.report;
    request(async signal => {
      const receipt = await api(base,{id,rows,confirmed},signal);
      show(null);
      setMessage("Study saved. Refreshing the report…");
      const latest = await api(base,undefined,signal);
      setHistory(latest);
      const record = latest.items.find(i => i.id===receipt.id);
      if (!record) throw Error("Open the study from history to view the saved report.");
      const report = await api(base+"/"+record.event,undefined,signal);
      show({report,kind:"saved",event:record.event});
      setMessage("Study saved. Feedback and reports are ready.");
      if (!signal.aborted) onSaved?.();
    });
  }
  const preview = current?.kind==="preview";
  return <div className="erPage" aria-busy={pending}>
    <section className="erControls">
      <div className="erImport">
        <div>
          <h2><FileCheck size={18}/> Independent evaluation</h2>
          <a href="#/research-validation">Review paired case results in Research Validation ↗</a>
          <p>Import anonymous counts for one study. Leave out prompts, replies, names and credentials.</p>
        </div>
        {admin && <>
          <input ref={fileInput} hidden type="file" aria-label="Evaluation file" accept=".csv,.json" disabled={pending} onChange={previewFile}/>
          <button disabled={pending} onClick={()=>fileInput.current.click()}><FileUp size={16}/> Import results</button>
        </>}
      </div>
      <div className="erLine erHistory">
        <History size={16}/>
        <select aria-label="Study history" disabled={pending} value={current?.event || current?.kind || ""}
          onChange={e=>open(e.target.value)}>
          {!current && <option value="" disabled>Choose a study</option>}
          {preview && <option disabled value="preview">Unsaved file preview</option>}
          {sample && <option value="example">View synthetic example</option>}
          {history.items.map(item => <option value={item.event} key={item.event}>
            {item.study_id} · {item.reviewer_id} · {item.evidence} · {item.date}
          </option>)}
        </select>
        {history.next && <button className="quiet" disabled={pending} onClick={()=>request(async signal=>{
          const more = await api(base+"?before="+history.next,undefined,signal);
          setHistory({items:[...history.items,...more.items],next:more.next});
        })}>Load older studies</button>}
        <small>{admin ? "CSV or JSON · 64 KB maximum" : "Only an administrator can import a study."}</small>
      </div>
      <Instructions sample={sample}/>
      {pending && <p role="status">Checking study data…</p>}
      {error && <p role="alert">{error}</p>}
      {message && <p role="status">{message}</p>}
      {preview && <div className="erConfirm">
        <label><input type="checkbox" disabled={pending} checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/>
          I reviewed the source label and counts. Save this anonymous study to workspace history.</label>
        <div className="erLine">
          <button disabled={pending || !confirmed} onClick={save}><Save size={15}/> Save study</button>
          <button className="quiet" disabled={pending} onClick={()=>sample ? open("example") : show(null)}><X size={15}/> Discard preview</button>
        </div>
      </div>}
    </section>
    {current && <EvaluationReport key={current.report.id+current.kind} result={current.report} example={current.kind==="example"}/>}
  </div>;
}
