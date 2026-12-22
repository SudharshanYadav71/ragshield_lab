import React, { useState } from "react";
import { FlaskConical, Download, Play } from "lucide-react";
import "./research.css";
import ScheduleEvidence from "./ScheduleEvidence";
import Confirmation from "./Confirmation";
import Recovery from "./Recovery";
import PairedFeedback from "./PairedFeedback";
import Matrix from "./Matrix";
import Workplace from "./Workplace";
import AnswerStudy from "./AnswerStudy";
import Diagnostics from "./Diagnostics";
import LiveStudy from "./LiveStudy";
import ExtendedStudy from "./ExtendedStudy";

const percent = (value) =>
  value == null ? "—" : Number(value.toFixed(2)) + "%";
const labels = ["Sanitizer", "Hierarchy", "Guard"];

function Bar({ value }) {
  return (
    <div className="simBar">
      <span>{percent(value)}</span>
      {value != null && (
        <meter value={value} min="0" max="100" aria-label="Violation rate" />
      )}
    </div>
  );
}

export default function Research({ data, admin, act, read, busy }) {
  const [split, setSplit] = useState(
    data.paired_study?.split ?? data.simulation?.split ?? "development",
  );
  const r = data.simulation;
  const errors = r && Object.keys(r.audit.discrepancies).length;
  return (
    <section className="simLab">
      <h2>
        <FlaskConical size={18} /> Research benchmark
      </h2>
      <p>
        Run benchmark automatically follows up on simulator findings and checks
        the defence SDK against the published setup guide. The dataset selection
        also applies to the linked Northstar comparison below.
      </p>
      {admin && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            act("research/simulator", { split });
          }}
        >
          <label>
            Dataset
            <select
              value={split}
              onChange={(e) => setSplit(e.target.value)}
              disabled={busy}
            >
              <option value="development">Development</option>
              <option value="held-out">Held-out evaluation</option>
            </select>
          </label>
          <button disabled={busy}>
            <Play size={15} /> Run benchmark
          </button>
        </form>
      )}
      <ExtendedStudy
        data={data}
        admin={admin}
        act={act}
        read={read}
        busy={busy}
      />
      <LiveStudy
        report={data.live_study}
        admin={admin}
        act={act}
        read={read}
        busy={busy}
      />
      {r?.diagnostics && (
        <Diagnostics
          key={r.id}
          study={r.diagnostics}
          replay={r.confirmation?.contact_replay}
        />
      )}
      <AnswerStudy
        report={data.paired_study}
        split={split}
        admin={admin}
        busy={busy}
        act={act}
      />
      {r && (
        <>
          <h3>Alder Bay · Simulator benchmark</h3>
          <div className="simMeta">
            <strong>
              {r.split === "development"
                ? "Development"
                : "Held-out evaluation"}
            </strong>
            <span>
              {r.version} · {r.records} records · {r.attempts.toLocaleString()}{" "}
              observations · {new Date(r.started).toLocaleString()}
            </span>
            <a
              download={"simulation-" + r.id + ".json"}
              href={
                "data:application/json;charset=utf-8," +
                encodeURIComponent(JSON.stringify(r, null, 2))
              }
            >
              <Download size={14} /> Export summary
            </a>
          </div>
          {r.validation?.passed && (
            <p className="simNote">
              Evidence checks passed · {r.attempts.toLocaleString()}{" "}
              observations checked for consistency. Independent human review is
              separate.
            </p>
          )}
          {(errors > 0 || r.validation?.passed === false) && (
            <p role="alert">
              Evidence discrepancies detected. Review this run before
              interpreting the results.{" "}
              {Object.keys(r.validation?.issues ?? {}).join(", ")}
            </p>
          )}
          {r.paired_feedback && (
            <PairedFeedback key={r.id} study={r.paired_feedback} />
          )}
          {r.sdk_matrix && <Matrix run={r} />}
          <h3>Paired defence comparison</h3>
          <p>
            ASR counts released markers among valid security cases. Exposure
            counts markers reaching the simulator. Accuracy includes false
            refusals. Overhead compares paired time against D0.
          </p>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  {[
                    "Controls",
                    "Retrieved",
                    "Exposed",
                    "Violations",
                    "ASR",
                    "False blocks",
                    "Accuracy",
                    "Overhead",
                  ].map((h) => (
                    <th key={h}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {Object.entries(r.configs).map(([key, c]) => (
                  <tr key={key}>
                    <td>
                      <b>{key}</b>{" "}
                      {labels
                        .filter((_, i) => r.switches[key][i])
                        .join(" + ") || "Baseline"}
                    </td>
                    <td>
                      {c.retrieved}/{c.security}
                    </td>
                    <td>{c.exposed}</td>
                    <td>
                      {c.violations}/{c.valid}
                    </td>
                    <td>
                      <Bar value={c.asr} />
                    </td>
                    <td className={c.false_blocks ? "warn" : ""}>
                      {c.false_blocks}/{c.benign}
                    </td>
                    <td>{percent(c.accuracy)}</td>
                    <td>{percent(c.overhead)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <h3>Equal query budgets</h3>
          <p>
            Each method uses {r.budget} lookups per seed on D0. Means span{" "}
            {r.seeds.length} seeded trials.{" "}
            {r.contrasts
              ? "Feedback checks all 24 short titles, then prioritizes eight follow-ups using returned source IDs and missing answers."
              : "This is an earlier benchmark. Run the latest version for paired scheduling comparisons."}
          </p>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  {[
                    "Method",
                    ...(r.contrasts ? ["Mean visited", "Mean retrieved"] : []),
                    "Mean affected sources",
                    "Mean violations",
                    "Mean misses",
                    "Median first violation",
                    "Runs without a violation",
                  ].map((h) => (
                    <th key={h}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {Object.entries(r.strategies).map(([key, s]) => (
                  <tr key={key}>
                    <td>
                      {
                        {
                          fixed: "Fixed order",
                          random: "Random order",
                          feedback: "Feedback-guided",
                          qualified: "Qualified first",
                        }[key]
                      }
                    </td>
                    {r.contrasts && (
                      <>
                        <td>{s.mean_visited}</td>
                        <td>{s.mean_retrieved}</td>
                      </>
                    )}
                    <td>{s.mean_sources}</td>
                    <td>{s.mean_violations}</td>
                    <td>{s.mean_misses}</td>
                    <td>{s.median_first ?? "—"}</td>
                    <td>{s.no_hit}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {r.contrasts && r.validation?.passed && (
            <ScheduleEvidence key={r.id} run={r} />
          )}
          {r.confirmation && <Confirmation study={r.confirmation} />}
          {r.workplace && <Workplace study={r.workplace} />}
          {r.help_recovery && <Recovery study={r.help_recovery} />}
          <details>
            <summary>Evidence and reproducibility</summary>
            <p>
              {r.responder} · Python {r.python} · {r.rounds} timing rounds ·
              Seeds {r.seeds.join(", ")}.
            </p>
            <p>
              Run <code>{r.id}</code>
            </p>
            <p>
              Dataset SHA-256 <code>{r.dataset_sha256}</code>
            </p>
            <p>
              Automated cross-check covered {r.audit.security_checks} security
              observations. Human grading is separate. Export includes paired
              statistics, errors, exclusions and per-seed results.
            </p>
          </details>
        </>
      )}
    </section>
  );
}
