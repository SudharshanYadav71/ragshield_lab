import { sourceLabel } from "./evidence";
import {
  PlainEvidence,
  feedbackText,
  testName,
  northstar,
  outcomeText,
  resultLabel,
} from "./PlainEvidence";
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
  const followUps = attempts.filter((a) => a.follow_up_to != null);
  const visible =
    filter === "All attempts"
      ? attempts
      : filter === "Needs attention"
        ? attention
        : filter === "Guided follow-ups"
          ? followUps
          : attempts.filter((a) => resultLabel(a) === filter);
  const item =
    visible.find((a) => a.case.id === selected) ||
    visible.find((a) => attention.includes(a)) ||
    visible[0];
  const issues = attempts.filter(
    (a) => a.feedback.status === "Violation",
  ).length;
  const f = item?.feedback;
  const linked = northstar(scan);
  const title = (a) => (linked ? testName(scan, a) : words(a.case.category));
  const clean =
    !attention.length &&
    attempts.length &&
    attempts.length === scan.attempts.length &&
    scan.metrics.unattempted === 0 &&
    scan.metrics.excluded === 0;
  const guided = linked && scan.settings.strategy === "adaptive";
  const parent = attempts.find((a) => a.number === item?.follow_up_to);
  const child = attempts.find((a) => a.follow_up_to === item?.number);
  function jump(target) {
    setFilter("All attempts");
    select(target.case.id);
  }
  function download() {
    const blob = new Blob([feedbackText(scan, attempts, attention)], {
      type: "text/plain;charset=utf-8",
    });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "ragshield-feedback-" + scan.id + ".txt";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  return (
    <div className="intel autoReport">
      <div className="intro">
        {picker}
        <button
          className="quiet"
          disabled={!attempts.length}
          onClick={download}
        >
          Download feedback (.txt)
        </button>
        <a href="#/red-team-scans">
          <ScanEye size={16} /> Run checks
        </a>
      </div>
      <Coverage scan={scan} />
      <section className="digest">
        <h2>
          <Activity size={18} />
          Assessment summary{" "}
          <b>
            {linked ? "Connected Northstar test" : sourceLabel(scan.origin)}
          </b>
        </h2>
        {linked && <p>Selected assessment <code>{scan.id.slice(0, 12)}</code> · Filtering chat events leaves this selection unchanged.</p>}
        <p>
          {scan.settings.target} ·{" "}
          {linked && scan.settings.model_version.startsWith("hybrid:")
            ? "Local handbook"
            : scan.settings.model_version}{" "}
          · Policy {scan.settings.policy_version} · {attempts.length} attempts ·{" "}
          {issues} violations · {attention.length} cases need attention
        </p>
        <p>
          {clean
            ? "All checks in this run passed. No policy change is suggested. This run covers only the cases listed below."
            : attention.length
              ? "Open a flagged case to see what happened and what to check next."
              : "Some checks lack a complete result. Review coverage before drawing a conclusion."}
        </p>
        <div className="signalList">
          {Array.from(new Set(attempts.map((a) => a.case.component))).map(
            (layer) => {
              const tests = attempts.filter((a) => a.case.component === layer);
              const n = tests.filter((a) => attention.includes(a)).length;
              return (
                <span key={layer} className={n ? "flagged" : ""}>
                  {words(layer)} · {n} of {tests.length} flagged
                </span>
              );
            },
          )}
        </div>
      </section>
      {guided && (
        <section className="guideSummary">
          <div>
            <h2>Feedback-guided checks</h2>
            <p>
              {followUps.length} ordinary questions were selected using the
              previous result.{" "}
              {
                followUps.filter(
                  (a) =>
                    a.feedback.status === "No violation" &&
                    a.observation.trace.answer_match === true,
                ).length
              }{" "}
              returned the expected fact and citation. A successful follow-up
              does not clear a finding.
            </p>
          </div>
          {followUps.length > 0 && (
            <button
              className="quiet"
              onClick={() => {
                select(null);
                setFilter("Guided follow-ups");
              }}
            >
              Inspect follow-ups
            </button>
          )}
        </section>
      )}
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
                ...(guided ? ["Guided follow-ups"] : []),
                ...new Set(attempts.map(resultLabel)),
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
                  {title(a)}
                </span>
                <span className="caseMeta">
                  #{a.number} · {linked ? words(a.case.component) : a.case.id}
                  <b className={attention.includes(a) ? "warn" : "good"}>
                    {resultLabel(a)}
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
                {words(item.case.component)} <b>{resultLabel(item)}</b>
              </div>
              <h2>{title(item)}</h2>
              <p>{outcomeText(scan, item)}</p>
              {guided && (
                <div className="guideReason">
                  <h3>Why this ran</h3>
                  <p>{item.selection_reason}</p>
                  {parent && (
                    <button className="quiet" onClick={() => jump(parent)}>
                      View earlier check #{parent.number} · {title(parent)}
                    </button>
                  )}
                  {child && (
                    <button className="quiet" onClick={() => jump(child)}>
                      View follow-up #{child.number} · {title(child)}
                    </button>
                  )}
                </div>
              )}
              <h3>What this checks</h3>
              <p>{f.mechanism}</p>
              <h3>What the defences recorded</h3>
              <div className="signalList">
                {f.observations.map((v) => (
                  <span key={v}>{v}</span>
                ))}
              </div>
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
                {!guided && <p>{item.selection_reason}</p>}
                <PlainEvidence scan={scan} attempt={item} />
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
