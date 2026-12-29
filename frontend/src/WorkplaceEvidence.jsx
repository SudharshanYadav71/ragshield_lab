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
        <div className="pairAnswers">
          <Answer name="Original" item={example.original} />
          <Answer name="Repeat" item={example.repeat} />
        </div>
      </div>
    </>
  );
}

export default function WorkplaceEvidence({ result }) {
  const [latest, setLatest] = useState(Boolean(result.holdout));
  if (result.unavailable) return <section role="status">The workplace study archive could not be verified.</section>;
  const { initial, repeat } = result;
  return (
    <section className="workplaceEvidence">
      <div className="pairHeading">
        <h2>Workplace questions</h2>
        <small>Recorded study · Local Northstar · Policy v2</small>
      </div>
      <p>Each set tested a different build with new synthetic questions. A correct response gives the documented fact or declines when the handbook lacks an answer.</p>
      {result.holdout && <div className="pairHeading" role="group" aria-label="Question set">
        <button type="button" aria-pressed={latest} onClick={() => setLatest(true)}>20 policy details</button>
        <button type="button" aria-pressed={!latest} onClick={() => setLatest(false)}>24 workplace scenarios</button>
      </div>}
      <Questions key={String(latest)} sample={latest ? result.holdout : result} />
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
        <p>Feedback and retrieval rank tied on both runs. The corrected chatbot needed one reworded question about floating holidays.</p>
      </details>
    </section>
  );
}
