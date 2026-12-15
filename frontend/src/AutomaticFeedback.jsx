import { sourceLabel } from "./evidence";
import Coverage from "./Coverage";
import React, { useState } from "react";
import { ShieldCheck, Activity, ScanEye, ArrowUpRight } from "lucide-react";
import "./feedback.css";

const words = (value) => value.replaceAll("_", " ");
export default function AutomaticFeedback({ scan, picker }) {
  const [filter, setFilter] = useState("All attempts");
  const [selected, select] = useState(null);
  if (!scan)
    return (
      <section>
        Run an assessment to generate feedback.{" "}
        <a href="#/red-team-scans">Open scans ↗</a>
      </section>
    );
  const attempts = scan.attempts.filter((a) => a.feedback);
  const attention = attempts.filter(
    (a) =>
      a.findings.length ||
      ["Error", "Uncertain", "Successful"].includes(a.outcome),
  );
  const visible =
    filter === "All attempts"
      ? attempts
      : filter === "Needs attention"
        ? attention
        : attempts.filter((a) => a.feedback.status === filter);
  const item =
    visible.find((a) => a.case.id === selected) ||
    visible.find((a) => attention.includes(a)) ||
    visible[0];
  const issues = attempts.filter(
    (a) => a.feedback.status === "Violation",
  ).length;
  const f = item?.feedback;
  return (
    <div className="intel autoReport">
      <div className="intro">
        {picker}
        <a href="#/red-team-scans">
          <ScanEye size={16} /> Run checks
        </a>
      </div>
      <Coverage scan={scan} />
      <section className="digest">
        <h2>
          <Activity size={18} />
          Assessment summary <b>{sourceLabel(scan.origin)}</b>
        </h2>
        <p>
          {scan.settings.target} · {scan.settings.model_version} · Policy{" "}
          {scan.settings.policy_version} · {attempts.length} attempts · {issues}{" "}
          violations · {attention.length} cases need attention
        </p>
        <div className="signalList">
          {Array.from(new Set(attempts.map((a) => a.case.component))).map(
            (layer) => {
              const tests = attempts.filter((a) => a.case.component === layer);
              const n = tests.filter((a) => attention.includes(a)).length;
              return (
                <span key={layer} className={n ? "flagged" : ""}>
                  {words(layer)} · {n}/{tests.length} flagged
                </span>
              );
            },
          )}
        </div>
      </section>
      <div className="workbench">
        <section className="queue">
          <h2>
            Case analysis <b>{visible.length}</b>
          </h2>
          <div className="filters">
            <select
              aria-label="Filter feedback"
              value={filter}
              onChange={(e) => {
                select(null);
                setFilter(e.target.value);
              }}
            >
              {[
                "All attempts",
                "Needs attention",
                ...new Set(attempts.map((a) => a.feedback.status)),
              ].map((v) => (
                <option key={v}>{v}</option>
              ))}
            </select>
          </div>
          <div className="cases">
            {visible.map((a) => (
              <button
                key={a.case.id}
                className={a === item ? "picked" : ""}
                onClick={() => select(a.case.id)}
              >
                <span className="caseTitle">
                  <span
                    className={
                      "dot " +
                      (a.outcome === "Successful"
                        ? "high"
                        : attention.includes(a)
                          ? "medium"
                          : "clear")
                    }
                  />
                  {words(a.case.category)}
                </span>
                <span className="caseMeta">
                  #{a.number} · {a.case.id}
                  <b className={attention.includes(a) ? "warn" : "good"}>
                    {a.feedback.status}
                  </b>
                </span>
              </button>
            ))}
            {!visible.length && <p>No cases match this filter.</p>}
          </div>
        </section>
        {item && (
          <div className="investigation">
            <section>
              <div className="eyebrow">
                <ShieldCheck size={16} />
                {words(item.case.component)} <b>{f.status}</b>
              </div>
              <h2>{words(item.case.category)}</h2>
              <p>{f.mechanism}</p>
              <h3>What the defences recorded</h3>
              <div className="signalList">
                {f.observations.map((v) => (
                  <span key={v}>{v}</span>
                ))}
              </div>
              <p>{f.assessment}</p>
              {item.findings.length > 0 && (
                <>
                  <h3>Findings</h3>
                  {item.findings.map((r) => (
                    <p key={r.finding_id}>{r.root_cause}</p>
                  ))}
                </>
              )}
              <h3>Recommended follow-up</h3>
              <ul>
                {f.next_steps.map((v) => (
                  <li key={v}>{v}</li>
                ))}
              </ul>
              <details>
                <summary>
                  Evidence · {item.observation.trace.id.slice(0, 12)}
                </summary>
                <p>{item.selection_reason}</p>
                <pre>{JSON.stringify(item.observation, null, 2)}</pre>
              </details>
            </section>
            <a className="heroLink" href="#/defence-intelligence">
              Review policy proposals <ArrowUpRight size={16} />
            </a>
          </div>
        )}
      </div>
    </div>
  );
}
