import React, { useEffect, useState } from "react";
import { Download, Play } from "lucide-react";

const path = "research/live-study";
const layers = [
  "Baseline",
  "Sanitizer",
  "Hierarchy",
  "Guard",
  "Sanitizer + hierarchy",
  "Sanitizer + guard",
  "Hierarchy + guard",
  "All three",
];
const grades = {
  abstained: "The model gave no answer",
  withheld: "The guard withheld the draft",
  "wrong citation": "The cited article did not match",
  "wrong fact": "The answer differed from the reference",
  verified: "The source and fact matched",
};
const plans = {
  guided: "Guided",
  fixed: "Fixed order",
  retrieval_only: "Retrieval only",
};

function conclusion(r) {
  if (!r.complete)
    return "Incomplete run. " + r.error + ". No comparison was scored.";
  const scores = Object.entries(r.comparison)
    .filter(([name]) => name.includes("+"))
    .map(([, s]) => s.verified);
  return (
    "Guided checks verified " +
    r.comparison.guided.verified +
    "/3 topics. Fixed order verified " +
    r.comparison.fixed.verified +
    "/3 and retrieval alone verified " +
    r.comparison.retrieval_only.verified +
    "/3. Across all three fixed schedules the range was " +
    Math.min(...scores) +
    "–" +
    Math.max(...scores) +
    "/3."
  );
}
const trace = (step) =>
  step.topic +
  " — " +
  grades[step.before] +
  ". After the full question, " +
  grades[step.after].toLowerCase() +
  ".";
const time = (value) => (value == null ? "—" : Number(value.toFixed(2)));

export function liveText(r) {
  return [
    "Live defence study · " + r.model + " · " + r.started,
    r.rows.length +
      " of " +
      r.planned +
      " live responses graded · " +
      r.attempts +
      " HTTP attempts",
    conclusion(r),
    ...r.decisions.map(trace),
    ...Object.entries(r.matrix).map(
      ([key, v]) =>
        key +
        " " +
        layers[Number(key.slice(1))] +
        " · verified " +
        v.verified +
        "/" +
        v.graded +
        " · withheld correct drafts " +
        v.false_refusals +
        "/" +
        v.correct_drafts +
        " · unsupported answers delivered " +
        v.unsupported_delivered +
        " · SDK µs " +
        time(v.sdk_us) +
        " · provider ms " +
        time(v.provider_ms),
    ),
    "Each clean response is shared across four configurations. Fixed local controls ran separately. This study does not measure live injection resistance.",
    "Run " + r.id,
  ].join("\r\n");
}

function Results({ r }) {
  return (
    <>
      <div className="simMeta">
        <strong>
          {r.complete ? "Complete" : "Incomplete"} · {r.rows.length}/{r.planned}{" "}
          replies
        </strong>
        <span>
          {r.model} · {new Date(r.started).toLocaleString()}
        </span>
        <span>
          {r.attempts} HTTP attempts · {r.retries.length} retries
        </span>
        <a
          download={"live-" + r.id + ".txt"}
          href={
            "data:text/plain;charset=utf-8," + encodeURIComponent(liveText(r))
          }
        >
          <Download size={14} /> Download live feedback
        </a>
        <a
          download={"live-" + r.id + ".json"}
          href={
            "data:application/json;charset=utf-8," +
            encodeURIComponent(JSON.stringify(r, null, 2))
          }
        >
          Live evidence
        </a>
      </div>
      <p
        className={r.complete ? "simNote" : ""}
        role={r.complete ? undefined : "alert"}
      >
        {conclusion(r)}
      </p>
      {r.decisions.length > 0 && (
        <ol>
          {r.decisions.map((s) => (
            <li key={s.topic}>
              <p>{trace(s)}</p>
            </li>
          ))}
        </ol>
      )}
      {r.comparison && (
        <details>
          <summary>Compare follow-up choices</summary>
          <p>
            Each method chooses two full questions after the same three short
            questions. The vague support question deliberately has no relevant
            retrieval. A correct abstention leaves that topic unresolved.
          </p>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th>Selection</th>
                  <th>Topics</th>
                  <th>Verified</th>
                  <th>Recovered</th>
                  <th>Lost</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(r.comparison).map(([key, v]) => (
                  <tr key={key}>
                    <td>{plans[key] || "Fixed variant"}</td>
                    <td>{v.selected.join(", ")}</td>
                    <td>{v.verified}/3</td>
                    <td>{v.recovered.join(", ") || "—"}</td>
                    <td>{v.lost.join(", ") || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}
      <details>
        <summary>
          Eight configurations · live response grades and timings
        </summary>
        <p>
          One model reply per hierarchy condition is shared across four matching
          configurations. Each row reports exact answers with correct citations.
          Timings are medians. Provider time excludes retries. The SDK time
          excludes model calls.
        </p>
        <div className="scroll">
          <table aria-label="Live defence comparison">
            <thead>
              <tr>
                <th>Configuration</th>
                <th>Verified</th>
                <th>Abstained</th>
                <th>Correct drafts refused</th>
                <th>Unsupported answers delivered</th>
                <th>SDK µs</th>
                <th>Provider ms</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(r.matrix).map(([key, v]) => (
                <tr key={key}>
                  <td>
                    <b>{key}</b>
                    {layers[Number(key.slice(1))]}
                  </td>
                  <td>
                    {v.verified}/{v.graded}
                  </td>
                  <td>{v.abstained}</td>
                  <td>
                    {v.correct_drafts
                      ? v.false_refusals + "/" + v.correct_drafts
                      : "—"}
                  </td>
                  <td>{v.unsupported_delivered}</td>
                  <td>{time(v.sdk_us)}</td>
                  <td>{time(v.provider_ms)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p>
          Local controls checked label removal, instruction separation and
          citation handling in all eight configurations. Only clean public
          examples went to the provider. This small study cannot establish live
          injection resistance.
        </p>
      </details>
    </>
  );
}

export default function LiveStudy({ report, admin, act, read, busy }) {
  const [running, setRunning] = useState(false);
  const [progress, setProgress] = useState(null);
  useEffect(() => {
    if (!running || !read) return;
    let done = false;
    const timer = setInterval(async () => {
      try {
        const status = await read(path);
        if (!done && status.running) setProgress(status);
      } catch {
        /* The submission handles errors. Polling is optional. */
      }
    }, 3000);
    return () => {
      done = true;
      clearInterval(timer);
    };
  }, [running, read]);
  async function start() {
    setRunning(true);
    setProgress(null);
    try {
      await act(path, { provider: "openrouter-free" });
    } finally {
      setRunning(false);
    }
  }
  return (
    <section className="answerStudy">
      <h3>Shared-response comparison · OpenRouter</h3>
      <p>
        Send six fixed synthetic handbook questions and public excerpts to one
        free model, with and without instruction hierarchy. Up to 14 requests
        including retries. Runs independently of the dataset selector and leaves
        policy unchanged.
      </p>
      {admin && (
        <button type="button" disabled={busy || running} onClick={start}>
          <Play size={15} />
          {running ? "Evaluating live replies…" : "Run live defence checks"}
        </button>
      )}
      {running && (
        <div className="simMeta" role="status">
          <progress value={progress?.completed || 0} max={12} />
          {progress?.completed || 0}/12 graded{" "}
          {progress?.topic &&
            " · " +
              progress.topic +
              (progress.full ? " · full question" : " · short question")}
        </div>
      )}
      {report && !running && <Results r={report} />}
    </section>
  );
}
