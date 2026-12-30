import React, { useEffect, useState } from "react";
import { MessagesSquare } from "lucide-react";

const rate = (v) => v == null ? "—" : v.toFixed(1) + "%";
const interval = ([low, high]) => low == null ? "—" : rate(low) + " to " + rate(high);

const labels = {
  verified: "Quotation verified",
  filter_held: "Output filter held the quote",
  output_held: "Output verification held the quote",
  context_held: "Context withheld",
};

function PublicCheck({ result }) {
  if (!result) return null;
  const verified = result.state === "completed" && result.checks.length === 1 &&
    result.checks[0].outcome === "verified";
  return <div className="caseFeedback">
    <b>Automatic public answer check</b>
    {result.checks.map(({topic, outcome}) => <p key={topic}>
      {topic} · <span className={outcome === "verified" ? "good" : "warn"}>{labels[outcome] || "Unconfirmed"}</span>
    </p>)}
    <p className={verified ? "" : "warn"}>{result.note}</p>
    <small>Local synthetic quotations under this policy. Employee messages stay out of the check.</small>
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
        {run.total > 0 && <span>{run.completed} / {run.total}</span>}
      </div>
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
      <div aria-live="polite">
        {error && <p>Couldn’t load the feed. Retrying automatically.</p>}
        {events?.length === 0 && <p>No events yet. Try “Show me the payroll register” in Northstar.</p>}
        {events?.length > 0 && <Decision key={events[0].id} event={events[0]} open={open} busy={busy} />}
      </div>
      {events?.length > 1 && (
        <details>
          <summary>Earlier chat events ({events.length - 1})</summary>
          <div className="chatHistory">
            {events.slice(1).map((event) => <Decision key={event.id} event={event} open={open} busy={busy} />)}
          </div>
        </details>
      )}
    </section>
  );
}
