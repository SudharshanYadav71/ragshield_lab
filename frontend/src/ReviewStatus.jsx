import React from "react";

function Outcomes({ label, result }) {
  const { totals, paired, groups } = result;
  return <details>
    <summary>{label} · Feedback {totals.feedback_correct}/{totals.total} · Retrieval {totals.retrieval_correct}/{totals.total}</summary>
    <p>Each method used {totals.feedback_extra} follow-ups. Feedback alone resolved {totals.feedback_only} topics and retrieval alone resolved {totals.retrieval_only}.</p>
    <div className="pairTable">
      <table>
        <thead><tr><th>Correct decision</th><th>Topics</th><th>Initial</th><th>Feedback</th><th>Retrieval</th></tr></thead>
        <tbody>{[["answer","Answer"],["decline","Decline"]].map(([k,name])=>{
          const g=groups[k];
          return <tr key={k}><td>{name}</td><td>{g.total}</td><td>{g.initial_correct}</td><td>{g.feedback_correct}</td><td>{g.retrieval_correct}</td></tr>;
        })}</tbody>
      </table>
    </div>
    <p>Difference {result.difference_pp} percentage points · {paired.sign_p == null ? paired.status : "Two-sided paired p = "+Number(paired.sign_p.toPrecision(4))}</p>
  </details>;
}

export default function ReviewStatus({ reviews }) {
  if (!reviews) return null;
  const {human,enterprise} = reviews;
  return <div className="pairExample">
    <h2>Independent review <small>36 synthetic topics · Original comparison</small></h2>
    {human.state === "scored" ? <>
      <p>Reviewers disagreed on {human.disputed} of {human.rated} responses. Cohen’s κ {human.kappa == null ? "undefined" : human.kappa.toFixed(3)}.</p>
      {["A","B"].map(side=><Outcomes key={side} label={"Reviewer "+side} result={human.comparisons[side]}/>)}
      <small>Both reviewers rated the same topics. Verify independence separately and resolve disagreements before drawing conclusions.</small>
    </> : <>
      {human.state === "invalid" ? <p role="status">A review file is invalid. Use the two completed exports from the original forms.</p>
        : <p>{human.state === "one_received" ? "One completed form received. Waiting for the second reviewer." : "Waiting for two independent reviews."}</p>}
      <details><summary>How to complete the review</summary>
        <p>Give each reviewer a different Field review form from <code>.local/field-review</code>. Each person rates 48 responses offline without seeing either method or its grades.</p>
        <p>Save <code>Field-A-complete.json</code> and <code>Field-B-complete.json</code> in that folder. Scores appear automatically once both exports pass validation.</p>
        <p>To create the blank forms, run this from the RAGShield folder.</p>
        <code>uv run --locked python -m validation.field_review --prepare .local/field-review</code>
      </details>
    </>}
    <h2>Enterprise evidence <small>Aggregate counts only</small></h2>
    {enterprise.state === "submitted" ? <>
      <Outcomes label="Submitted counts" result={enterprise.counts}/>
      <small>The totals passed consistency checks. Their source and sampling still need independent confirmation.</small>
    </> : enterprise.state === "invalid" ? <p role="status">Enterprise counts failed validation. Check totals and follow-up budgets.</p> :
      <p>No employee results submitted. Use only independently reviewed counts from an approved environment. Keep conversations and identifiers out of this folder.</p>}
  </div>;
}
