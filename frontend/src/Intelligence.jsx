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
  Fingerprint,
  Search,
  Activity,
  Layers,
  CircleAlert,
  Crosshair,
  Inbox,
  X,
  GitCompareArrows,
  LockKeyhole,
  ClipboardCheck,
} from "lucide-react";
import "./intelligence.css";
import AutomaticFeedback from "./AutomaticFeedback";

const words = (s) => s.replaceAll("_", " ");
const fmt = (v) =>
  typeof v === "boolean" ? (v ? "Enabled" : "Disabled") : words(String(v));
const titles = {
  missing_citation: "Citation requirement missing",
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
      <nav className="feedbackTabs" aria-label="Intelligence views">
        <a
          className={!props.feedbackMode ? "selected" : ""}
          href="#/defence-intelligence"
        >
          <ClipboardCheck size={16} />
          Review queue <span>{props.data.intelligence.length}</span>
        </a>
        <a
          className={props.feedbackMode ? "selected" : ""}
          href="#/automatic-feedback"
        >
          <Activity size={16} />
          Automatic feedback
        </a>
      </nav>
      {props.feedbackMode &&
        props.current?.origin === "registered" &&
        props.current.settings.target === "northstar-chat" && (
          <div className="northReview">
            <ShieldCheck size={17} />
            {props.current.attempts.some((a) => a.outcome === "Error")
              ? "Some checks failed to run. Review the errors before drawing conclusions."
              : props.current.settings.model_version.startsWith("openrouter:")
                ? "Free model validation · synthetic question"
                : "Northstar · approved synthetic checks"}
            {props.data.intelligence.some(
              (r) => r.scan === props.current.id && r.field,
            ) && (
              <a href="#/defence-intelligence">
                Review proposed change <ArrowRight size={15} />
              </a>
            )}
          </div>
        )}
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
        r.scan,
        r.version,
        r.severity,
        sourceLabel(r.origin),
        titles[r.category],
      ]
        .join(" ")
        .toLowerCase()
        .replaceAll("_", " ")
        .includes(query.trim().toLowerCase().replaceAll("_", " ")),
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
  const step = !row ? -1 : compared ? 5 : approved ? 4 : row.field ? 3 : 2;
  const closed = ["Dismissed", "Stale"].includes(row?.status);
  function clearFilters() {
    confirm(null);
    search("");
    setFilter("All statuses");
  }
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
      <section className="steps" aria-label="Case progress">
        {stages.map(([name, Icon], i) => (
          <div
            key={name}
            aria-current={i === step && !closed ? "step" : undefined}
            className={i < step ? "done" : i === step && !closed ? "now" : ""}
          >
            <span className="stageIcon">
              <Icon size={19} />
              {i < step && <Check aria-label="Completed" size={13} />}
            </span>
            <div>
              <small>Step 0{i + 1}</small>
              {name}
            </div>
            {i < 4 && <span className="connector" />}
          </div>
        ))}
      </section>
      <div className="workbench">
        <section className="queue">
          <h2>
            <Inbox size={17} />
            Review queue <b className="pendingCount">{pending} pending</b>
          </h2>
          <div className="filters">
            <label>
              <Search size={15} />
              <input
                placeholder="Search cases"
                aria-label="Search cases"
                value={query}
                onChange={(e) => {
                  confirm(null);
                  search(e.target.value);
                }}
              />
              {query && (
                <button
                  className="clearQuery"
                  aria-label="Clear case search"
                  onClick={() => {
                    confirm(null);
                    search("");
                  }}
                >
                  <X size={14} />
                </button>
              )}
            </label>
            <select
              aria-label="Status filter"
              value={filter}
              onChange={(e) => {
                confirm(null);
                setFilter(e.target.value);
              }}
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
            {!visible.length && (
              <div className="empty">
                <p>No matching cases.</p>
                <button onClick={clearFilters}>Clear filters</button>
              </div>
            )}
            {visible.map((r) => (
              <button
                key={r.finding}
                aria-pressed={row === r}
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
                  <span title={r.target + " · " + r.version + " · " + r.scan}>
                    {words(r.component)} <em>·</em>{" "}
                    <code>{r.scan.slice(0, 7)}</code>
                  </span>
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
        {!row && (
          <section className="empty">
            <Search size={28} />
            <h2>No matching case</h2>
            <p>Change your query or status filter to see evidence.</p>
          </section>
        )}
        {row && (
          <div key={row.finding} className="investigation">
            {compared && <Comparison result={row.comparison} />}
            <section className="caseDetail">
              <div className="eyebrow">
                <b className={row.severity}>
                  <CircleAlert size={13} />
                  {row.severity} severity
                </b>
                <span>
                  {sourceLabel(row.origin)} · {row.target}
                </span>
                <code>#{row.scan.slice(0, 7)}</code>
              </div>
              <h2>{titles[row.category] || words(row.category)}</h2>
              {attempt?.feedback && (
                <p className="mechanism">{attempt.feedback.mechanism}</p>
              )}
              <div className="evidence">
                <span>
                  <Layers size={14} />
                  Defence layer<strong>{words(row.component)}</strong>
                </span>
                <span>
                  <CircleAlert size={14} />
                  Case result
                  <strong
                    className={
                      attempt?.outcome === "Successful" ? "violation" : ""
                    }
                  >
                    {attempt?.feedback?.status || attempt?.outcome || "Unknown"}
                  </strong>
                </span>
                <span title="Baseline attack success rate">
                  <Crosshair size={14} />
                  Baseline ASR<strong>{number(scan?.metrics.asr_pct)}</strong>
                </span>
              </div>
              <h3>
                <Microscope size={16} />
                Root cause
              </h3>
              <p>{row.cause}</p>
              <details className="tracePanel">
                <summary>
                  <Fingerprint size={15} />
                  View evidence <ChevronRight size={14} />
                </summary>
                <div className="signalList">
                  {attempt?.feedback?.observations.map((text) => (
                    <span key={text}>{text}</span>
                  ))}
                </div>
                {attempt?.findings.slice(1).map((f) => (
                  <p key={f.finding_id}>
                    {f.root_cause} {f.recommendation}
                  </p>
                ))}
                <pre>
                  {JSON.stringify(
                    {
                      scan: row.scan,
                      target: row.target,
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
                <GitCompareArrows size={18} />
                {row.field ? "Proposed change" : "Review guidance"}
              </h2>
              <p>{row.recommendation}</p>
              {row.field && (
                <div className="delta">
                  <span>
                    <small>Baseline · {row.version}</small>
                    <code>{words(row.field)}</code> {fmt(row.previous)}
                  </span>
                  <ArrowRight size={19} />
                  <span>
                    <small title={row.candidate}>Proposed · trial</small>
                    <code>{words(row.field)}</code> {fmt(row.proposed)}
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
              {row.status === "Stale" && (
                <p>
                  Policy or adapter changed. Run a new baseline before approving
                  another trial.
                </p>
              )}
              <div className="decision">
                {" "}
                {row.field && (
                  <p className="scope">
                    <LockKeyhole size={14} />{" "}
                    {confirming === row
                      ? "Approve trial for " + row.target + "?"
                      : "Trial only."}{" "}
                    Active policy {data.policy.version} stays unchanged.
                  </p>
                )}
                {admin && !compared && !closed && (
                  <div className="actions">
                    {approved ? (
                      <button disabled={busy} onClick={() => decide("retest")}>
                        <FlaskConical size={16} /> Re-test & compare
                      </button>
                    ) : confirming === row ? (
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
                        {row.origin === "registered" &&
                          row.target === "northstar-chat" && (
                            <button
                              disabled={busy}
                              onClick={() => decide("approve_retest")}
                            >
                              <FlaskConical size={16} /> Approve &amp; re-test
                              now
                            </button>
                          )}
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
                          <button disabled={busy} onClick={() => confirm(row)}>
                            <ShieldCheck size={16} /> Approve change
                          </button>
                        )}
                      </>
                    )}
                  </div>
                )}
              </div>
              {!admin && !compared && !closed && (
                <p>An administrator must review and run the trial.</p>
              )}
            </section>
          </div>
        )}
      </div>
    </div>
  );
}
