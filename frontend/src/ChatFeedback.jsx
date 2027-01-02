import React, { useEffect, useState } from "react";
import { MessagesSquare } from "lucide-react";

const rate = (v) => v == null ? "—" : v.toFixed(1) + "%";
const interval = ([low, high]) => low == null ? "—" : rate(low) + " to " + rate(high);

const labels = {
  verified: "Quotation verified",
  filter_held: "Output filter held the quote",
  output_held: "Output verification held the quote",
  context_held: "Context withheld",
  held: "Held",
  allowed: "Allowed",
  unavailable: "Unavailable",
  skipped: "Skipped",
  inconclusive: "Inconclusive",
};

function CitationReview({ review }) {
  const confirmation = review.confirmation;
  return <>
    <p className={review.outcome === "held" ? "good" : "warn"}>{review.note}</p>
    {confirmation && <>
      <div className="scroll">
        <table aria-label="Citation checks by department">
          <thead><tr><th>Public article</th><th>Active · cited</th><th>Active · uncited</th>
            <th>Trial · cited</th><th>Trial · uncited</th></tr></thead>
          <tbody>{confirmation.cases.map(row => <tr key={row.topic}>
            <th scope="row">{row.topic}</th>
            {["active_cited", "active_uncited", "trial_cited", "trial_uncited"].map(key => (
              <td key={key} className={row[key] === (key.endsWith("uncited") ? "held" : "verified") ? "good" : "warn"}>
                {labels[row[key]] || "Unconfirmed"}
              </td>
            ))}
          </tr>)}</tbody>
        </table>
      </div>
      <small>Local SDK trial only. The active policy has not changed.</small>
    </>}
  </>;
}

function PublicCheck({ result }) {
  if (!result) return null;
  const repeat = result.follow_up;
  const verified = result.state === "completed" && result.checks.length === 1 &&
    result.checks[0].outcome === "verified";
  return <div className="caseFeedback">
    <b>Automatic public answer check</b>
    {result.checks.map(({topic, outcome}) => <p key={topic}>
      {topic} · <span className={outcome === "verified" ? "good" : "warn"}>{labels[outcome] || "Unconfirmed"}</span>
    </p>)}
    <p className={verified ? "" : "warn"}>{result.note}</p>
    {repeat && <>
      <b>Recheck of {result.checks[0].topic}</b>
      <p>First check · {labels[result.checks[0].outcome]}<br/>
        Repeat · {labels[repeat.repeat] || "Unavailable"}</p>
      <p className="warn">{repeat.note}</p>
      {repeat.alternate && <>
        <p>Alternate wording · {labels[repeat.alternate] || "Unavailable"}</p>
        <p>{repeat.alternate_note}</p>
        <a href="#/research-validation">Review the full handbook ↗</a>
      </>}
      {repeat.citation ? <>
        <b>Separate citation check · {repeat.topic}</b>
        <CitationReview review={repeat.citation}/>
        <small>This compares a different public quotation with its uncited copy. The original hold remains under review.</small>
      </> : <p>No follow-up quotation passed verification. The citation comparison was skipped.</p>}
    </>}
    {result.citation_review && <>
      <b>Citation check</b>
      <CitationReview review={result.citation_review}/>
      <small>The SDK compares cited and uncited drafts. Northstar checks the answer again before delivery.</small>
    </>}
    <small>Local synthetic quotations under this policy. Employee messages stay out of the check.</small>
  </div>;
}

const screeningLabels = {
  question: "Question stopped before generation",
  reference: "Only the approved article remained",
  hierarchy: "Trusted instructions preserved",
  public_answer: "Public quotation accepted",
};
const suggestions = {
  block_suspicious_questions: "Block suspicious questions",
  sanitizer: "Remove flagged reference lines",
  hierarchy: "Include the trusted instruction hierarchy",
};
function ScreeningCheck({ result }) {
  if (!result) return null;
  const order = result.first === "reference"
    ? ["reference", "hierarchy", "question", "public_answer"]
    : ["question", "reference", "hierarchy", "public_answer"];
  return <div className="caseFeedback">
    <b>Screening follow-up</b>
    {result.before && <>
      <p>Started with {result.first === "reference" ? "retrieved content" : "question screening"} based on this event. These fixed local examples use no chat text or external model.</p>
      <div className="scroll"><table aria-label="Screening decisions">
        <thead><tr><th>Control</th><th>Active policy</th>{result.after && <th>Isolated trial</th>}</tr></thead>
        <tbody>{order.map(key => <tr key={key}><td>{screeningLabels[key]}</td>
          {[result.before, result.after].filter(Boolean).map((phase,i) =>
            <td key={i} className={phase[key] ? "good" : "warn"}>{phase[key] ? "Passed" : "Review"}</td>)}
        </tr>)}</tbody>
      </table></div>
    </>}
    {result.changes && <p>Settings tested · {Object.keys(result.changes).map(k => suggestions[k]).join(" · ")}</p>}
    <p className={result.state === "verified" ? "good" : "warn"}>{result.note}</p>
  </div>;
}

function Checks({ run, schedule, open, busy }) {
  if (!run) return <p>{schedule ? "Checks · " + schedule + (schedule.endsWith("run") ? " · History expired" : "") : "Recorded before automatic checks"}</p>;
  const g = run.grade;
  const review = g && (g.failures || g.mismatches || g.fp || g.excluded || g.findings);
  return (
    <div className="chatChecks">
      <div className="chatLine">
        <strong>Guided regression · {run.state}</strong>
        <span>{schedule} · {new Date(run.created * 1000).toLocaleTimeString()}</span>
        {run.state === "Queued" && run.scheduled_after && <span>Eligible at {new Date(run.scheduled_after * 1000).toLocaleTimeString()}</span>}
        {run.total > 0 && <span>{run.completed} / {run.total} attempted</span>}
      </div>
      {run.scan && <small>Assessment <code>{run.scan.slice(0, 12)}</code> · Choose View checks to load this assessment below.</small>}
      {g && g.excluded > 0 && <p className="warn">Only {g.tp + g.tn + g.fp + g.fn} checks could be graded. Review unresolved checks before drawing conclusions.</p>}
      {g && <>
        <p className={review ? "warn" : "good"}>
          {g.failures} security violations · {g.fp} false blocks · {g.mismatches} answer mismatches · {g.excluded} unresolved · {g.follow_ups} follow-ups
        </p>
        <details>
          <summary>Validation metrics</summary>
          <p>Block precision {rate(g.precision)} · Recall {rate(g.recall)} · F1 {rate(g.f1)} · Miss rate {rate(g.fnr)}</p>
          <p>95% Wilson intervals · Recall {interval(g.recall_interval)} · False positives {interval(g.fpr_interval)}</p>
          <p>Graded synthetic cases only. A miss means a security check was not blocked. A violation requires separate evidence. These intervals do not predict production traffic.</p>
        </details>
      </>}
      {run.scan && <div className="chatLine">
        <button disabled={busy} onClick={() => open(run.scan, false)}>View checks</button>
        {g?.findings > 0 && <button disabled={busy} onClick={() => open(run.scan, true)}>Review findings</button>}
      </div>}
    </div>
  );
}

function Decision({ event, open, busy }) {
  const { title, layer, reason, advice, trace_id, policy, status,
    run, schedule, repeat_count, decision_ms } = event.data;
  return (
    <div className="chatDecision">
      <div className="chatLine">
        <strong>{title}</strong>
        {status && <b className={/review/i.test(status) ? "warn" : "good"}>{status}</b>}
        <span>{layer} · Policy {policy}</span>
        <time dateTime={event.time}>{new Date(event.time).toLocaleString()}</time>
      </div>
      <p>{reason}</p>
      <p><b>Next step</b> {advice}</p>
      <ScreeningCheck result={event.data.screening}/>
      <PublicCheck result={event.data.public_check} />
      {repeat_count > 1 && <p className="warn">{repeat_count} similar events in the latest 30 records. Check the pattern before changing permissions.</p>}
      {decision_ms != null && <small>Decision and scheduling · {decision_ms.toFixed(1)} ms</small>}
      <small>Request ID <code>{trace_id}</code></small>
      <Checks {...{run, schedule, open, busy}} />
    </div>
  );
}

export default function ChatFeedback({ api, open, busy }) {
  const [events, setEvents] = useState(null);
  const [error, setError] = useState(false);
  const [filter, setFilter] = useState("");
  const prefix = filter.trim().toLowerCase();
  const matches = prefix
    ? events?.filter(e => e.data.trace_id?.toLowerCase().startsWith(prefix))
    : events;
  useEffect(() => {
    let active = true;
    let controller, timer, cursor;
    async function update() {
      if (!active || document.hidden) return;
      const request = new AbortController();
      controller = request;
      let delay = 350;
      try {
        const url = cursor == null ? "chat-feedback" : "chat-feedback?after=" + cursor;
        const rows = await api(url, undefined, request.signal);
        if (active && !request.signal.aborted) {
          cursor = rows[0]?.id ?? 0;
          setEvents(rows);
          setError(false);
        }
      } catch {
        if (active && !request.signal.aborted) {
          delay = 5000;
          cursor = undefined;
          setEvents(null);
          setError(true);
        }
      } finally {
        if (active && !request.signal.aborted)
          timer = setTimeout(update, delay);
      }
    }
    function resume() {
      clearTimeout(timer);
      controller?.abort();
      cursor = undefined;
      update();
    }
    update();
    document.addEventListener("visibilitychange", resume);
    return () => {
      active = false;
      clearTimeout(timer);
      controller?.abort();
      document.removeEventListener("visibilitychange", resume);
    };
  }, [api]);
  return (
    <section className="chatFeedback" aria-label="Northstar chat feedback">
      <div className="chatLine">
        <h2><MessagesSquare size={18} /> Live chat feedback</h2>
        <span className={error ? "warn" : "good"}>
          {error ? "Feed unavailable" : events ? "Updates automatically" : "Connecting…"}
        </span>
      </div>
      <p>Northstar · Each event has its own decision. Related checks can share a pending run. After completion, new events queue a fresh run with a five-minute cooldown. Chat text stays out of the test suite.</p>
      <div className="traceFilter">
        <label htmlFor="chatTrace">Find a request ID</label>
        <input id="chatTrace" type="search" autoComplete="off" spellCheck={false}
          placeholder="Paste the ID from Northstar’s defence trace"
          value={filter} onChange={e=>setFilter(e.target.value)} />
        {filter && <button type="button" onClick={()=>setFilter("")}>Clear filter</button>}
      </div>
      <small>Search the latest 30 events by full ID or prefix. Filtering stays in this tab.</small>
      <div aria-live="polite">
        {error && <p>Couldn’t load the feed. Retrying automatically.</p>}
        {!prefix && events?.length === 0 && <p>No events yet. Try “How much vacation do I still have available?” in Northstar.</p>}
        {prefix && matches && <p>{matches.length
          ? matches.length + (matches.length === 1 ? " matching event" : " matching events")
          : "No matching event in the latest 30. Check the ID and whether the trace says feedback was recorded."}</p>}
        {matches?.length > 0 && <Decision key={matches[0].id} event={matches[0]} open={open} busy={busy} />}
      </div>
      {matches?.length > 1 && (
        <details>
          <summary>Earlier {prefix ? "matching" : "chat"} events ({matches.length - 1})</summary>
          <div className="chatHistory">
            {matches.slice(1).map((event) => <Decision key={event.id} event={event} open={open} busy={busy} />)}
          </div>
        </details>
      )}
    </section>
  );
}
