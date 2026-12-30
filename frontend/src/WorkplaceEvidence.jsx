import React, { useState } from "react";
import "./operations.css";

const descriptions = {
  verified: "Correct article and fact",
  abstained: "Correctly declined",
  wrong_source: "Wrong article",
  wrong_fact: "Required detail missing",
  unsupported_answer: "Article did not support an answer",
  withheld: "Withheld for review",
  missing: "Missed an available answer",
};

function Answer({ name, item }) {
  return (
    <div>
      <strong>{name} · {descriptions[item.grade]}</strong>
      <blockquote>
        {item.excerpt || "No handbook excerpt returned."}
        {item.citation && <footer>{item.citation}</footer>}
      </blockquote>
    </div>
  );
}

function Questions({ sample }) {
  const { examples, first_correct, repeat_correct } = sample;
  const [index, setIndex] = useState(() => Math.max(0, examples?.findIndex(
    x => x.original.grade !== x.repeat.grade
  ) ?? 0));
  const example = examples[index];
  return (
    <>
      <div className="serviceStats">
        <div><span>First attempt</span><strong>{first_correct}/{examples.length}</strong></div>
        <div><span>Repeat after fixes</span><strong>{repeat_correct}/{examples.length}</strong></div>
        <div><span>Independent review</span><strong>Pending</strong></div>
      </div>
      <small>Repeat scores use known questions. Accuracy on other questions can differ.</small>
      <div className="pairExample">
        <label>Inspect a question
          <select value={index} onChange={e=>setIndex(Number(e.target.value))}>
            {examples.map((x,i)=><option value={i} key={x.question}>
              {i+1}. {x.question}
            </option>)}
          </select>
        </label>
        <p><strong>{example.question}</strong></p>
        <p>{example.expected ? "Expected handbook detail · "+example.expected : "The handbook does not cover this detail. A correct response should decline."}</p>
        {example.advice && <div className="caseFeedback">
          <strong>Automatic feedback</strong>
          <p>{example.advice}</p>
          {example.followup && <p>Follow-up question — {example.followup}<br/>
            <strong>Outcome · {descriptions[example.outcome.grade]}</strong>
          </p>}
        </div>}
        <div className="pairAnswers">
          <Answer name="Original" item={example.original} />
          <Answer name="Repeat" item={example.repeat} />
        </div>
      </div>
    </>
  );
}

function Followups({ sample }) {
  const { methods, distinct_scheduled } = sample.analysis;
  const size = sample.examples.length;
  return <>
    <details>
      <summary>Feedback and comparison results</summary>
      <p>These tests use prewritten questions and reference labels. Feedback prioritizes unsupported answers, then incorrect answers and missed facts. Each method gets the same number of follow-ups. The {distinct_scheduled} distinct follow-ups were shared across methods.</p>
      <div className="pairTable">
        <table>
          <thead><tr><th>Method</th><th>Extra calls</th><th>Correct</th><th>Complete topics</th></tr></thead>
          <tbody>{[["initial","First answer"],["feedback","Answer feedback"],["rank","Retrieval rank"],["fixed","Fixed order"]].map(([key,label])=>
            <tr key={key}><td>{label}</td><td>{methods[key].calls}</td>
              <td>{methods[key].correct}/{size}</td><td>{methods[key].complete_topics}/{size/2}</td></tr>
          )}</tbody>
        </table>
      </div>
      <p>Each topic needs both a correct answer and a correct decline. The three methods tied. The improvement on the repeat came from changes to the chatbot.</p>
    </details>
    <details>
      <summary>Recorded OpenRouter checks · No local fallback</summary>
      <p>Each run asked three synthetic questions. Times include retrieval and defence checks. These samples do not measure service uptime.</p>
      {sample.hosted.map((run,i)=><div className="pairTable" key={run.started}>
        <strong>Run {i+1} · {run.verified}/{run.checks.length} verified</strong>
        <table>
          <thead><tr><th>Topic</th><th>Model</th><th>Elapsed</th><th>Result</th></tr></thead>
          <tbody>{run.checks.map(row=><tr key={row.topic}>
            <td>{row.topic}</td><td>{row.model || "—"}</td>
            <td>{row.seconds == null ? "—" : row.seconds+" s"}</td><td>{row.grade}</td>
          </tr>)}</tbody>
        </table>
      </div>)}
    </details>
  </>;
}

function Pilot({ result }) {
  const { before, repeat, gained, lost } = result;
  const { feedback, rank, fixed } = before.methods;
  return <section className="workplaceEvidence">
    <div className="pairHeading">
      <h2>Workplace wording pilot</h2>
      <small>Separate study · {before.topics} synthetic topics · Local handbook</small>
    </div>
    <p>The first answer resolved {before.initial_correct}/{before.topics} questions. Each method had {feedback.calls} follow-ups.</p>
    <div className="serviceStats">
      {[["Fixed order",fixed.correct],["Feedback",feedback.correct],["Retrieval",rank.correct]].map(([label,n])=>
        <div key={label}><span>{label}</span><strong>{n}/{before.topics}</strong></div>)}
    </div>
    <p>Feedback and retrieval shared {before.overlap} selections. {before.paired.sign_p == null
      ? "The methods resolved the same topics. No paired differences were available to test."
      : "Two-sided paired p = "+before.paired.sign_p}</p>
    <div className="caseFeedback">
      <strong>Repeat after routing changes · {repeat}/{before.topics}</strong>
      <p>First answers gained {gained} correct decisions and lost {lost}. These questions were used to improve the chatbot, so the repeat measures regression performance.</p>
      {result.alternates && <p>Alternative phrasings across the three builds · {result.alternates.map(n=>n+"/"+before.topics).join(" → ")}. Each phrasing covers the same topic as its original question.</p>}
    </div>
  </section>;
}

function NewComparison({ report }) {
  const { methods: study, sample, observations, transfer } = report;
  const arms = [
    ["feedback", "Missed public facts first"],
    ["rank", "Retrieval rank"],
    ["earlier", "Unsupported answers first"],
    ["fixed", "Fixed order"],
  ];
  return (
    <section className="workplaceEvidence">
      <div className="pairHeading">
        <h2>Follow-up comparison</h2>
        <small>Recorded study · 36 synthetic topics · Policy v2</small>
      </div>
      <p>The first attempt resolved {study.initial_correct} of {study.topics} questions. Each method could replace eight answers. The research harness used reference labels to assign follow-ups.</p>
      <div className="pairTable">
        <table>
          <thead><tr><th>Method</th><th>Correct</th><th>Gained</th><th>Lost</th><th>Average over tie orders</th></tr></thead>
          <tbody>{arms.map(([key,label]) => {
            const m = study.methods[key];
            return <tr key={key}><td>{label}</td><td>{m.correct}/{study.topics}</td><td>{m.gained.length}</td><td>{m.lost.length}</td><td>{m.mean_correct_over_ties.toFixed(2)}</td></tr>;
          })}</tbody>
        </table>
      </div>
      <p>Feedback and retrieval shared {study.overlap} selections. Feedback alone resolved {study.paired.guided_only.length} additional topics. Retrieval alone resolved {study.paired.other_only.length}. The difference is inconclusive (paired p = {study.paired.sign_p}).</p>
      <details>
        <summary>Separate wording check · {transfer.first}/{transfer.size} → {transfer.repeat}/{transfer.size}</summary>
        <p>Both builds answered the same {transfer.size} previously unused questions. The updated routes gained {transfer.gained} and lost {transfer.lost}. These questions were written for selected handbook topics. Independent employee traffic has not been evaluated.</p>
      </details>
      <details>
        <summary>OpenRouter sampling · {sample.verified}/{sample.planned} verified</summary>
        <p>{new Date(report.start).toLocaleString()} · One check per minute. {sample.within_10s} verified within ten seconds. Separate local recovery checks passed {sample.local_verified} times. These samples cannot establish continuous uptime.</p>
        <div className="sampleStrip">{observations.map(r =>
          <div key={r.second} title={r.result} className={r.result==="pass" ? "samplePass" : "sampleMiss"}>
            <span>+{r.second/60}m</span>
            <strong>{r.ms==null ? "—" : (r.ms/1000).toFixed(1)+"s"}</strong>
            <small>{r.result==="pass" ? "Verified" : r.local==="pass" ? "Local only" : "Missed"}</small>
          </div>)}
        </div>
      </details>
    </section>
  );
}

export default function WorkplaceEvidence({ result }) {
  const [group, setGroup] = useState(result.conditions ? "conditions" : result.holdout ? "holdout" : "scenarios");
  if (result.unavailable) return <section role="status">The workplace study archive could not be verified.</section>;
  const { initial, repeat } = result;
  return (
    <>
    {result.pilot && <Pilot result={result.pilot}/>}
    {result.comparison && <NewComparison report={result.comparison}/>}
    <section className="workplaceEvidence">
      <div className="pairHeading">
        <h2>Workplace questions</h2>
        <small>Recorded studies · Northstar · Policy v2</small>
      </div>
      <p>Each set tested a different build with synthetic questions. A correct response gives the documented fact or declines when the handbook lacks an answer.</p>
      {result.conditions && <p>Floating holiday recheck · <strong>{result.conditions.holiday}/36</strong> correct on the first attempt, up from {repeat.initial.correct}/36.</p>}
      {result.holdout && <div className="pairHeading" role="group" aria-label="Question set">
        {result.conditions && <button type="button" aria-pressed={group==="conditions"} onClick={() => setGroup("conditions")}>24 policy conditions</button>}
        <button type="button" aria-pressed={group==="holdout"} onClick={() => setGroup("holdout")}>20 policy details</button>
        <button type="button" aria-pressed={group==="scenarios"} onClick={() => setGroup("scenarios")}>24 workplace scenarios</button>
      </div>}
      <Questions key={group} sample={result[group] || result} />
      {group==="conditions" && <Followups sample={result.conditions}/>}
      <details>
        <summary>Compare follow-up methods on 18 paired topics</summary>
        <p>A separate study asked 36 questions, two per topic. Each method used the same number of follow-ups within each run. Selection used offline reference labels.</p>
        <div className="pairTable">
          <table>
            <thead><tr><th>Method</th><th>Original study</th><th>After fixes</th></tr></thead>
            <tbody>{[["initial","First answer"],["fixed","Fixed order"],["rank","Retrieval rank"],["feedback","Answer feedback"]].map(([key,label])=>
              <tr key={key}><td>{label}</td>
                {[initial,repeat].map((run,i)=><td key={i}>{run[key].correct}/36 · {run[key].calls} extra</td>)}
              </tr>
            )}</tbody>
          </table>
        </div>
        <p>Feedback and retrieval rank tied on both earlier runs. One question about floating holidays needed rewording at that time. The later holiday recheck is shown separately.</p>
      </details>
    </section>
    </>
  );
}
