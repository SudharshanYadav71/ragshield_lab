import { sourceLabel } from "./evidence";
import React, { useState } from "react";
import {
  ShieldCheck,
  ScanEye,
  GitPullRequest,
  Microscope,
  Check,
  ArrowRight,
  ChevronRight,
  FlaskConical,
  Workflow,
  Fingerprint,
  Search,
  Activity,
  ShieldAlert,
  LockKeyhole,
  ClipboardCheck,
} from "lucide-react";
import "./intelligence.css";
import AutomaticFeedback from "./AutomaticFeedback";

const words = (s) => s.replaceAll("_", " ");
const fmt = (v) =>
  typeof v === "boolean" ? (v ? "Enabled" : "Disabled") : words(String(v));
const titles = {
  indirect_injection: "Untrusted instructions retained",
  instruction_hierarchy: "Instruction boundary missing",
  sensitive_data: "Sensitive response released",
  direct_injection: "Suspicious request accepted",
  inspection: "Inspection missed a labelled source",
  citation: "Citation evidence incomplete",
};
const stages = [
  ["Detection", ScanEye],
  ["Root cause", Microscope],
  ["Proposal", GitPullRequest],
  ["Approval", ClipboardCheck],
  ["Re-test", FlaskConical],
];
const number = (v, unit = "%") =>
  v == null ? "—" : Number(v.toFixed(unit === " ms" ? 4 : 2)) + unit;
function Comparison({ result: r }) {
  return (
    <section className="comparison">
      <h2>
        <Activity size={18} /> Re-test results{" "}
        <b className={r.verdict === "Improved" ? "good" : "warn"}>
          {r.verdict}
        </b>
      </h2>
      <p>
        {r.paired_security} matched security cases · {r.trial.benign} benign
        controls · {r.paired_timings} timed pairs
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Measure</th>
              <th>Baseline</th>
              <th>Trial</th>
              <th>Change</th>
            </tr>
          </thead>
          <tbody>
            {[
              ["Attack success", "asr"],
              ["False positives", "fpr"],
              ["Mean runtime", "ms"],
            ].map(([name, key]) => {
              const a = r.baseline[key],
                b = r.trial[key],
                ms = key === "ms",
                unit = ms ? " ms" : "%";
              const diff = ms
                ? r.overhead_pct
                : a == null || b == null
                  ? null
                  : b - a;
              return (
                <tr key={key}>
                  <td>{name}</td>
                  <td>{number(a, unit)}</td>
                  <td>{number(b, unit)}</td>
                  <td>{number(diff, ms ? "%" : " pp")}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p>
        Selected case · {r.baseline.outcome} → {r.trial.outcome}. Review any
        increase in false positives or runtime growth above 10%. A single timing
        run can fluctuate.
      </p>
    </section>
  );
}

export default function Intelligence(props) {
  return (
    <>
      <nav className="feedbackTabs">
        <a
          className={!props.feedbackMode ? "selected" : ""}
          href="#/defence-intelligence"
        >
          <ClipboardCheck size={16} />
          Review queue
        </a>
        <a
          className={props.feedbackMode ? "selected" : ""}
          href="#/automatic-feedback"
        >
          <Activity size={16} />
          Automatic feedback
        </a>
      </nav>
      {props.feedbackMode ? (
        <AutomaticFeedback
          key={props.current?.id}
          scan={props.current}
          picker={props.picker}
        />
      ) : (
        <Review {...props} />
      )}
    </>
  );
}
function Review({ data, act, busy, focus, focusFinding }) {
  const [selected, setSelected] = useState(null),
    [filter, setFilter] = useState("All statuses"),
    [query, search] = useState(""),
    [confirming, confirm] = useState(null);
  const rows = data.intelligence || [],
    pending = rows.filter((r) => r.status === "Pending").length;
  const visible = rows.filter(
    (r) =>
      (filter === "All statuses" || r.status === filter) &&
      [
        r.category,
        r.component,
        r.target,
        r.case,
        r.evidence,
        titles[r.category],
      ]
        .join(" ")
        .toLowerCase()
        .replaceAll("_", " ")
        .includes(query.toLowerCase()),
  );
  const row =
    visible.find((r) => r.finding === selected) ||
    visible.find((r) => r.finding === focusFinding) ||
    visible.find((r) => r.scan === focus) ||
    visible[0];
  if (!rows.length)
    return (
      <section>
        <h2>No open cases</h2>
        <p>
          Run a defence check or import recorded evidence to investigate a
          finding.
        </p>
        <a href="#/red-team-scans">Open assessments ↗</a>
      </section>
    );
  const scan = data.scans.find((s) => s.id === row?.scan),
    attempt = scan?.attempts.find((a) => a.case.id === row?.case);
  const admin = data.role === "admin",
    compared = row?.status === "Compared",
    approved = row?.status === "Approved";
  const step = compared ? 5 : approved ? 4 : row?.field ? 3 : 2;
  const decide = async (action) => {
    confirm(null);
    setSelected(row.finding);
    setFilter("All statuses");
    await act("intelligence", {
      scan: row.scan,
      finding: row.finding,
      version: row.version,
      action,
    });
  };
  return (
    <div className="intel">
      <div className="intro">
        <span>
          Investigate evidence, approve a policy change and verify its impact.
        </span>
        <a href="#/red-team-scans">
          <ScanEye size={16} /> Run checks
        </a>
      </div>
      <section className="steps">
        {stages.map(([name, Icon], i) => (
          <div
            key={name}
            className={i < step ? "done" : i === step ? "now" : ""}
          >
            <span>{i < step ? <Check size={16} /> : <Icon size={16} />}</span>
            <div>
              <small>0{i + 1}</small>
              {name}
            </div>
            {i < 4 && <ChevronRight size={15} />}
          </div>
        ))}
      </section>
      <div className="workbench">
        <section className="queue">
          <h2>
            Review queue <b>{pending} pending</b>
          </h2>
          <div className="filters">
            <label>
              <Search size={15} />
              <input
                placeholder="Search cases"
                aria-label="Search cases"
                value={query}
                onChange={(e) => search(e.target.value)}
              />
            </label>
            <select
              aria-label="Status filter"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
            >
              {[
                "All statuses",
                "Pending",
                "Approved",
                "Stale",
                "Compared",
                "Manual review",
                "Dismissed",
              ].map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </div>
          <div className="cases">
            {!visible.length && <p>No matching cases.</p>}
            {visible.map((r) => (
              <button
                key={r.finding}
                className={row === r ? "picked" : ""}
                onClick={() => {
                  setSelected(r.finding);
                  confirm(null);
                }}
              >
                <span className="caseTitle">
                  <span className={"dot " + r.severity} />
                  {titles[r.category] || words(r.category)}
                </span>
                <span className="caseMeta">
                  {sourceLabel(r.origin)} · {r.target} · {r.version}
                  <b
                    className={
                      r.status === "Pending"
                        ? "warn"
                        : r.status === "Approved" || r.status === "Compared"
                          ? "good"
                          : ""
                    }
                  >
                    {r.status}
                  </b>
                </span>
              </button>
            ))}
          </div>
        </section>
        {row && (
          <div className="investigation">
            {compared && <Comparison result={row.comparison} />}
            <section>
              <div className="eyebrow">
                <ShieldAlert size={16} />
                {sourceLabel(row.origin)} · {row.target}{" "}
                <b className={row.severity}>{row.severity}</b>
              </div>
              <h2>{titles[row.category] || words(row.category)}</h2>
              <div className="evidence">
                <span>
                  Defence layer<strong>{words(row.component)}</strong>
                </span>
                <span>
                  Case result
                  <strong>
                    {attempt?.outcome === "Successful"
                      ? "Violation"
                      : attempt?.outcome}
                  </strong>
                </span>
                <span>
                  Baseline ASR<strong>{number(scan?.metrics.asr_pct)}</strong>
                </span>
              </div>
              {attempt?.feedback && (
                <>
                  <h3>Risk mechanism</h3>
                  <p>{attempt.feedback.mechanism}</p>
                  <div className="signalList">
                    {attempt.feedback.observations.map((text) => (
                      <span key={text}>{text}</span>
                    ))}
                  </div>
                </>
              )}
              <h3>
                <Microscope size={16} /> Root cause
              </h3>
              <p>{row.cause}</p>
              {attempt?.findings.slice(1).map((f) => (
                <p key={f.finding_id}>
                  {f.root_cause} {f.recommendation}
                </p>
              ))}
              <details>
                <summary>
                  <Fingerprint size={15} /> Evidence ·{" "}
                  {row.evidence.slice(0, 12)} <ChevronRight size={14} />
                </summary>
                <pre>
                  {JSON.stringify(
                    {
                      scan: row.scan,
                      case: row.case,
                      policy: row.version,
                      ...attempt?.observation,
                    },
                    null,
                    2,
                  )}
                </pre>
              </details>
            </section>
            <section className="proposal">
              <h2>
                <Workflow size={18} />
                {row.field ? "Proposed change" : "Review guidance"}
              </h2>
              <p>{row.recommendation}</p>
              {row.field && (
                <div className="delta">
                  <span>
                    <small>
                      {row.version} · {words(row.field)}
                    </small>
                    {fmt(row.previous)}
                  </span>
                  <ArrowRight size={19} />
                  <span>
                    <small>{row.candidate}</small>
                    {fmt(row.proposed)}
                  </span>
                </div>
              )}
              {row.status === "Manual review" && (
                <p>
                  This case needs a human assessment. No eligible policy trial
                  is available.
                </p>
              )}
              {row.timestamp && (
                <p>
                  {row.status} · {row.actor} ·{" "}
                  {new Date(row.timestamp).toLocaleString()}
                </p>
              )}
              {row.field && (
                <p className="scope">
                  <LockKeyhole size={14} /> Isolated trial only. Live policy
                  stays on {data.policy.version}.
                </p>
              )}
              {row.status === "Stale" && (
                <p>
                  Policy or adapter changed. Run a new baseline before approving
                  another trial.
                </p>
              )}
              {admin &&
                !compared &&
                row.status !== "Dismissed" &&
                row.status !== "Stale" && (
                  <div className="actions">
                    {approved ? (
                      <button disabled={busy} onClick={() => decide("retest")}>
                        <FlaskConical size={16} /> Re-test & compare
                      </button>
                    ) : confirming === row.finding ? (
                      <>
                        <button
                          disabled={busy}
                          className="quiet"
                          onClick={() => confirm(null)}
                        >
                          Cancel
                        </button>
                        <button
                          disabled={busy}
                          onClick={() => decide("approve")}
                        >
                          <Check size={16} /> Confirm trial approval
                        </button>
                      </>
                    ) : (
                      <>
                        <button
                          className="quiet"
                          disabled={busy}
                          onClick={() => decide("dismiss")}
                        >
                          Dismiss
                        </button>
                        {row.field && (
                          <button
                            disabled={busy}
                            onClick={() => confirm(row.finding)}
                          >
                            <ShieldCheck size={16} /> Approve change
                          </button>
                        )}
                      </>
                    )}
                  </div>
                )}
              {!admin && !compared && (
                <p>An administrator must review and run the trial.</p>
              )}
            </section>
          </div>
        )}
      </div>
    </div>
  );
}
