import React, { useEffect, useState } from "react";
import { Activity } from "lucide-react";
import "./operations.css";

export default function Operations({ read }) {
  const [snapshot, setSnapshot] = useState(null);
  const [offline, setOffline] = useState(false);
  useEffect(() => {
    const abort = new AbortController();
    let timer;
    async function refresh() {
      try {
        if (!document.hidden) {
          const sample = await read("operations", undefined, abort.signal);
          if (!abort.signal.aborted) {
            setSnapshot(sample);
            setOffline(false);
          }
        }
      } catch {
        if (!abort.signal.aborted) setOffline(true);
      } finally {
        if (!abort.signal.aborted) timer = setTimeout(refresh, 15000);
      }
    }
    refresh();
    return () => {
      abort.abort();
      clearTimeout(timer);
    };
  }, [read]);

  if (offline) return <section role="alert">Service metrics unavailable. Retrying in 15 seconds.</section>;
  if (!snapshot) return <section>Reading service metrics…</section>;
  const { series, requests, active, limited, errors, p95_upper_ms, overflow } = snapshot;
  const provider = snapshot.provider;
  const max = Math.max(1, ...series);
  return (
    <section className="servicePulse">
      <h2><Activity size={18}/> API activity <small>Current process · Last 5 min</small></h2>
      <div className="serviceStats">
        {[
          ["Requests", requests], ["In progress", active],
          ["Server errors",errors], ["Rate limited",limited],
          ["95th percentile", overflow ? "> 60 s" : p95_upper_ms ? "≤ "+p95_upper_ms+" ms":"—"],
        ].map(([label,value]) => <div key={label}><span>{label}</span><strong>{value}</strong></div>)}
      </div>
      <div className="serviceBars" role="img" aria-label={requests+" requests over 30 ten-second intervals"}>
        {series.map((n,i)=><i key={i} title={n+" requests"} style={{height:n ? Math.max(5,n*100/max)+"%" : "1px"}}/>)}
      </div>
      <div className="serviceAxis"><span>5 minutes ago</span><span>Requests per 10 seconds</span><span>Now</span></div>
      {errors > 0 && <p role="status">Server errors recorded. Check service readiness and the application logs.</p>}
      {limited > 0 && <p role="status">Requests reached the rate limit. Check traffic volume and scheduled jobs.</p>}
      <small>Refreshes every 15 seconds. Includes local checks. Latency is the upper edge of the measured time range.</small>
      {provider && <div className="pairExample">
        <h2>OpenRouter activity <small>Northstar · Last 32 attempts</small></h2>
        {provider.state === "unknown" ? <p role="status">Northstar counters unavailable. Check the linked chatbot.</p> : <>
          <p>Chat routing · {provider.state.replaceAll("_"," ")}</p>
          <div className="serviceStats">
            {[["Attempts",provider.attempts],["Excerpt selected",provider.selected],["No excerpt",provider.abstained],
              ["Paused",provider.paused],["Unavailable",provider.unavailable]].map(([label,n])=>
              <div key={label}><span>{label}</span><strong>{n}</strong></div>)}
          </div>
          <small>Counts reset when Northstar restarts. A selection still has to pass the output guard. This panel makes no model calls.</small>
        </>}
      </div>}
    </section>
  );
}
