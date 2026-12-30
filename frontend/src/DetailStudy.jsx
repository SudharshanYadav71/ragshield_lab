import React, { useEffect, useState } from "react";
import { BookOpenCheck, Play } from "lucide-react";
import "./operations.css";

const methods = [
  ["feedback","Answer feedback"],["retrieval","Retrieval"],["fixed","Fixed order"],["reference","With reference answers"],
];

function Results({ sample }) {
  const [preview,setPreview]=useState(false);
  const [index,setIndex]=useState(()=>{
    const gain=sample.examples.findIndex(x=>x.selected && !x.initial && x.outcome);
    return gain<0 ? 0 : gain;
  });
  const x=sample.examples[index];
  const view=preview?sample.preview:sample.full;
  const { guided_only,other_only,sign_p }=view.paired;
  return <>
    <div className="pairHeading" role="group" aria-label="Evidence view">
      <button aria-pressed={!preview} onClick={()=>setPreview(false)}>Full answers</button>
      <button aria-pressed={preview} onClick={()=>setPreview(true)}>One-sentence simulation</button>
    </div>
    {preview && <p>Only the first sentence is shown initially in this simulation. The same follow-up responses are reused. These are the same topics as the full-answer comparison.</p>}
    <div className="serviceStats">
      <div><span>Initial answers</span><strong>{view.initial}/{sample.topics}</strong></div>
      {methods.slice(0,2).map(([k,label])=><div key={k}><span>{label}</span><strong>{view.methods[k].correct}/{sample.topics}</strong></div>)}
      <div><span>Shared selections</span><strong>{view.shared}/{view.methods.feedback.calls}</strong></div>
    </div>
    <p>Feedback alone resolved {guided_only.length} topics. Retrieval alone resolved {other_only.length}. {sign_p==null ? "No differing outcomes to compare." : "Two-sided paired p = "+Number(sign_p.toPrecision(4))+"."}</p>
    <details>
      <summary>Compare all four methods</summary>
      <div className="pairTable"><table>
        <thead><tr><th>Selection</th><th>Follow-ups</th><th>Resolved</th><th>Gained</th><th>Lost</th></tr></thead>
        <tbody>{methods.map(([k,label])=>{
          const v=view.methods[k];
          return <tr key={k}><td>{label}</td><td>{v.calls}</td><td>{v.correct}</td><td>{v.gains.length}</td><td>{v.losses.length}</td></tr>;
        })}</tbody>
      </table></div>
      <p>The reference method uses the answer key. The two primary methods rank the weaker of the two word matches, using either the returned quote or the first retrieved article.</p>
    </details>
    {!preview && <div className="pairExample">
      <label>Inspect an employee question
        <select value={index} onChange={e=>setIndex(Number(e.target.value))}>
          {sample.examples.map((item,i)=><option value={i} key={i}>{item.topic} · {item.selected ? item.initial && !item.outcome ? "Regression" : item.outcome && !item.initial ? "Recovered" : "Rechecked" : "Initial answer"}</option>)}
        </select>
      </label>
      <p>{x.question}</p>
      <div className="pairAnswers">
        <div><strong>Initial response</strong><blockquote>{x.quote || "No answer released"}
          {x.proof && <footer>Verified quotation · {x.proof.article} · {x.proof.first===x.proof.last?"Sentence "+x.proof.first:"Sentences "+x.proof.first+"–"+x.proof.last}</footer>}
        </blockquote></div>
        {x.selected && <div><strong>Automatic follow-up</strong><p>{x.followup}</p>
          <blockquote>{x.replacement || "No answer released"}</blockquote></div>}
      </div>
      <div className="caseFeedback">
        <strong>{x.selected ? x.outcome ? "Both details confirmed on recheck" : x.initial ? "Regression · Review the lost answer" : "Still incomplete" : "Initial decision retained"}</strong>
        <p>{x.diagnosis}</p>
        <small>Initial word matches · First part {x.cues[0]}% · Second part {x.cues[1]}%. {x.ranked ? "Retrieval selected this topic." : "Retrieval kept the initial answer."}</small>
      </div>
    </div>}
    <small>{new Date(sample.started).toLocaleString()} · {sample.followups} distinct follow-ups · {sample.ranges} verified quotations · {sample.held} initial holds. This study measures handbook answer completeness.</small>
  </>;
}

export default function DetailStudy({ archive, latest, admin, busy, act, read }) {
  const [original,showOriginal]=useState(false);
  const [running,setRunning]=useState(false);
  const [progress,setProgress]=useState(null);
  useEffect(()=>{
    if(!running || !read) return;
    const controller=new AbortController();
    let timer;
    async function poll(){
      try {
        const state=await read("research/live-study",undefined,controller.signal);
        if(!controller.signal.aborted && state.stage) setProgress(state);
      } catch {
        // The collection itself reports any failure.
      } finally {
        if(!controller.signal.aborted) timer=setTimeout(poll,4000);
      }
    }
    poll();
    return ()=>{controller.abort();clearTimeout(timer);};
  },[running,read]);
  async function run(){
    setRunning(true);setProgress(null);
    try {
      const updated=await act("research/followups",{source:"two-details"});
      if(updated?.two_details) showOriginal(false);
    } finally {setRunning(false);}
  }
  const sample=original?archive:latest||archive;
  return <section className="workplaceEvidence detailStudy">
    <div className="pairHeading">
      <h2><BookOpenCheck size={18}/> Two-detail handbook check</h2>
      {admin && <button disabled={busy||running} onClick={run}><Play size={14}/>{running?"Checking answers…":"Run two-detail check"}</button>}
    </div>
    <p>Northstar answers two questions per public handbook topic. Each method can replace up to 12 answers. Clarifications use approved wording and run once per selected topic on the local chatbot.</p>
    {running && <p role="status">{progress ? (progress.stage==="initial"?"Initial questions":"Follow-ups")+" · "+progress.completed+" of "+progress.total+" requests completed" : "Starting local comparison…"} · Allow a few minutes for request limits.</p>}
    {archive && latest && <div className="pairHeading" role="group" aria-label="Collection">
      <button aria-pressed={!original} onClick={()=>showOriginal(false)}>Latest local run</button>
      <button aria-pressed={original} onClick={()=>showOriginal(true)}>Original study</button>
    </div>}
    {sample?.unavailable ? <p role="alert">This collection could not be verified.</p> : sample && <>
      <small>{sample===archive?"Original study · Before chatbot corrections":"Local repeat · Known synthetic topics"}</small>
      <Results key={sample.id} sample={sample}/>
    </>}
  </section>;
}
