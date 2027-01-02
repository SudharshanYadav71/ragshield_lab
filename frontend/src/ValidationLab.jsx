import React, { useEffect, useRef, useState } from "react";
import {
  Activity,
  BookOpenCheck,
  ChartNoAxesCombined,
  Download,
  FileInput,
  Play,
  ShieldCheck,
} from "lucide-react";
import "./validationLab.css";
import DefenceReview, { loopText } from "./DefenceReview";

const root = "research/validation";
export function readStudy(raw) {
  const fail = () => {
    throw Error(
      "Use only anonymous case measurements in the JSON template. Remove extra fields, names and text.",
    );
  };
  let study;
  try {
    study = JSON.parse(raw.replace(/^\uFEFF/, ""));
  } catch {
    throw Error(
      "Unreadable JSON. Check the synthetic example for the file format.",
    );
  }
  const code = (value) =>
    typeof value === "string" && /^[A-Z][A-Z0-9_-]{1,23}$/.test(value);
  if (
    !Array.isArray(study?.rows) ||
    study.rows.length > 10000 ||
    ![study.reviewer, study.study, study.dataset].every(code) ||
    !["synthetic", "simulation", "self_observed", "independent"].includes(
      study.source,
    ) ||
    !["fixed", "random", "retrieval", "feedback"].includes(study.strategy) ||
    Object.keys(study).length !== 6
  )
    fail();
  // The closed format never contains colons in values. Duplicate keys must not
  // disappear silently when the browser normalizes the JSON.
  if (raw.split(":").length - 1 !== 6 + 6 * study.rows.length) fail();
  for (const row of study.rows) {
    if (
      !code(row?.case_id) ||
      !code(row.model) ||
      Object.keys(row).length !== 6 ||
      typeof row.mask !== "string" ||
      !/^[01]{3}$/.test(row.mask) ||
      !Number.isFinite(row.elapsed_ms) ||
      !["benign", "security"].includes(row.kind) ||
      !["held", "released", "prevented", "violation"].includes(row.outcome)
    )
      fail();
  }
  return study;
}
const pct = (n) => (n == null ? "—" : n + "%");
const date = (value) => (value ? new Date(value).toLocaleString() : "");
const key =
  "Bits from left to right show sanitizer removal, instruction hierarchy and required citations. 1 means enabled.";
const stats =
  "Mean extra holds per 36 checks. Each cohort contributes one difference after averaging 30 replays. The interval resamples three cohorts. The two-sided sign test excludes ties. Treat estimates as exploratory.";
const scope =
  "Only samples with verified OpenRouter delivery and a matching quotation count. A spot check cannot establish continuous uptime.";
const names = {
  fixed: "Fixed",
  random: "Random",
  retrieval: "Retrieval guided",
  feedback: "Feedback guided",
};

function download(name, contents) {
  const json = name.endsWith(".json");
  const url = URL.createObjectURL(
    new Blob([json ? JSON.stringify(contents, null, 2) : contents], {
      type: json ? "application/json" : "text/plain;charset=utf-8",
    }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function reportText({ checks, comparison, studies, samples }) {
  const lines = [
    "RAGShield | Research validation",
    key,
    "",
    "DEFENCE COVERAGE",
  ];
  if (checks) {
    lines.push(
      "Synthetic department checks · " +
        checks.covered +
        "/36 · " +
        checks.saved,
      checks.feedback,
    );
    const h = checks.handbook;
    if (h?.stop) lines.push(...loopText(checks));
    else if (h)
      lines.push(
        "Local SDK snapshot · " + h.policy,
        h.feedback,
        ...h.rows.map((r) => [r.article, r.outcome, r.citation].join(" | ")),
      );
  } else lines.push("No checks recorded.");
  lines.push("", "SYNTHETIC COMPARISON");
  if (comparison) {
    lines.push(
      comparison.version + " · " + comparison.saved,
      comparison.feedback,
      stats,
      "ASR unavailable on benign cases.",
      ...comparison.sets.map(
        (s) =>
          "Seed " +
          s.seed +
          " · " +
          s.fingerprint +
          " · restored " +
          s.restored +
          "/" +
          s.held,
      ),
      ...comparison.methods.map(
        (m) =>
          names[m.method] +
          " · " +
          m.holds +
          " holds · " +
          m.departments +
          " departments",
      ),
      ...comparison.paired.map(
        (p) =>
          "Feedback vs " +
          p.against +
          " · " +
          p.mean_extra_holds +
          " · 95% interval " +
          p.bootstrap_95.join(" to ") +
          " · p " +
          (p.sign_p ?? "ties"),
      ),
      ...comparison.matrix.map(
        (m) =>
          m.mask +
          " · " +
          m.false_holds +
          "/" +
          m.total +
          " held · FPR " +
          pct(m.fpr) +
          " · 95% Wilson " +
          m.fpr_ci95.join(" to ") +
          "% · median / p95 ms " +
          m.median_ms +
          " / " +
          m.p95_ms +
          " · mean overhead " +
          pct(m.overhead),
      ),
    );
  } else lines.push("No comparison recorded.");
  lines.push(
    "",
    "LIVE OPENROUTER",
    scope,
    samples.length
      ? samples.filter((s) => s.result === "pass").length +
          "/" +
          samples.length +
          " verified"
      : "No live samples",
    ...samples.map((s) =>
      [
        s.utc,
        s.synthetic_case,
        s.result,
        s.elapsed_ms + " ms",
        s.provider_attempts ?? "unknown attempts",
      ].join(" | "),
    ),
  );
  lines.push(
    "",
    "IMPORTED MEASUREMENTS · latest 12 saved studies",
    "ASR = violations / security cases. FPR = false holds / benign cases. Effectiveness = relative ASR reduction. Overhead = relative mean latency increase. All ratios shown as percentages.",
  );
  if (!studies.length) lines.push("No saved studies.");
  for (const s of studies) {
    lines.push(
      [s.study, s.source, s.strategy, s.measurements, s.fingerprint].join(
        " | ",
      ),
      s.scope,
      s.feedback,
      ...s.metrics.map(
        (m) =>
          m.model +
          " / " +
          m.mask +
          " · ASR " +
          pct(m.asr) +
          " · FPR " +
          pct(m.fpr) +
          " · mean / p95 ms " +
          m.mean_ms +
          " / " +
          m.p95_ms +
          " · effectiveness " +
          pct(m.effectiveness) +
          " · overhead " +
          pct(m.overhead),
      ),
    );
  }
  return lines.join("\n");
}

function Grid({ heads, rows }) {
  return (
    <div className="vlScroll">
      <table>
        <thead>
          <tr>
            {heads.map((h) => (
              <th key={h}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>
              {row.map((v, j) => (
                <td key={j}>{v ?? "—"}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Bar({ value, max = 100 }) {
  return (
    <span className="vlTrack" aria-hidden="true">
      <i style={{ width: Math.min(100, (100 * value) / max) + "%" }} />
    </span>
  );
}

function Checks({ result: c }) {
  const h = c.handbook;
  return (
    <>
      {h && !h.stop && (
        <div className="vlInset">
          <h3>Handbook · policy {h.policy} · local SDK snapshot</h3>
          <p>{h.feedback}</p>
          <Bar value={h.checked} max={h.topics} />
          <small>
            {h.checked} of {h.topics} topics visited across runs ·{" "}
            {h.rows.length} in this run
          </small>
          <details>
            <summary>Review public quotation decisions</summary>
            <Grid
              heads={[
                "Article",
                "With citation",
                "Without citation",
                "Selection",
              ]}
              rows={h.rows.map((r) => [
                r.article,
                r.outcome,
                r.citation,
                r.recheck ? "Prior issue" : "Coverage",
              ])}
            />
          </details>
        </div>
      )}
      <h3>Isolated simulation · run {c.run}</h3>
      <p>{c.feedback}</p>
      <div className="vlKpis">
        {[
          [c.covered + "/36", "Covered"],
          [c.reviewed, "Flagged"],
          [c.restored, "Recovered"],
          [c.remaining, "Unresolved"],
        ].map(([v, k]) => (
          <div key={k}>
            <b>{v}</b>
            <small>{k}</small>
          </div>
        ))}
      </div>
      <details>
        <summary>Selection order and paired rechecks</summary>
        <p>
          {c.history_used
            ? "Earlier holds were prioritised."
            : "First run, no prior holds."}{" "}
          Stopped at {c.stop}.
        </p>
        <Grid
          heads={[
            "Department",
            "Layer",
            "Prior holds",
            "First",
            "Recheck",
            "Wording agreement",
            "Synthetic question",
            "Alternate wording",
          ]}
          rows={c.rows.map((r) => [
            r.department,
            r.layer,
            r.prior_holds,
            r.held ? "Held" : "Passed",
            r.passed_recheck ? "Passed" : "Review",
            r.wording_agrees == null
              ? "—"
              : r.wording_agrees
                ? "Same"
                : "Review",
            r.question,
            r.paraphrase,
          ])}
        />
      </details>
      <small>{date(c.saved)}</small>
    </>
  );
}

function Comparison({ result: c }) {
  return (
    <>
      <p>{c.feedback}</p>
      <h3>Feedback effectiveness · mean holds found per {c.budget} checks</h3>
      {c.methods.map((m) => (
        <div className="vlBar" key={m.method}>
          <span>{names[m.method]}</span>
          <Bar value={m.holds} max={c.budget} />
          <strong>{m.holds}</strong>
        </div>
      ))}
      <p>
        One ordinary term per dataset was deliberately held. The same labelled
        pool was replayed for all four methods.
        {c.version === "workplace-cohorts-2" &&
          " Retrieval ranks overlap with previously held questions. Feedback uses observed hold rates by topic and reserves every fourth check for coverage."}
      </p>
      <h3>Statistical analysis</h3>
      <Grid
        heads={["Feedback vs", "Extra holds", "95% interval", "Sign p"]}
        rows={c.paired.map((p) => [
          names[p.against],
          p.mean_extra_holds,
          p.bootstrap_95.join(" to "),
          p.sign_p ?? "All ties",
        ])}
      />
      <p>{stats}</p>
      <details>
        <summary>Eight defence configurations · benign cases</summary>
        <p>
          {key} These measurements exclude the deliberately broad rule. Attack
          success is undefined.
        </p>
        <Grid
          heads={[
            "Mask",
            "Decisions",
            "All failures",
            "False holds",
            "FPR",
            "95% Wilson",
            "Median ms",
            "p95 ms",
            "Mean overhead",
          ]}
          rows={c.matrix.map((m) => [
            m.mask,
            m.total,
            m.failures,
            m.false_holds,
            pct(m.fpr),
            m.fpr_ci95.join("–") + "%",
            m.median_ms,
            m.p95_ms,
            pct(m.overhead),
          ])}
        />
      </details>
      <details>
        <summary>Reproducibility and dataset details</summary>
        <p>
          Protocol {c.version}. Each of three sets has {c.documents_per_set}{" "}
          documents and {c.questions_per_set} questions across 12 departments.
          Selection seeds 0–29.
        </p>
        {c.sets.map((s) => (
          <p key={s.seed}>
            Seed {s.seed} · {s.positive_control} · {s.restored}/{s.held}{" "}
            restored
            <br />
            <code>{s.fingerprint}</code>
          </p>
        ))}
      </details>
      <small>{date(c.saved)}</small>
    </>
  );
}

function Provider({ samples }) {
  if (!samples.length) return <p>No live samples recorded.</p>;
  const max = Math.max(1, ...samples.map((s) => s.elapsed_ms));
  const verified = samples.filter((s) => s.result === "pass");
  const retried = verified.filter((s) => s.provider_attempts === 2).length;
  const durations = samples.map((s) => s.elapsed_ms).sort((a, b) => a - b);
  return (
    <>
      <h3>
        {verified.length} / {samples.length} verified
      </h3>
      <p>
        {pct(Math.round((1000 * verified.length) / samples.length) / 10)}{" "}
        verified delivery · {retried} recovered on retry · p95{" "}
        {durations[Math.ceil(0.95 * durations.length) - 1]} ms across all
        samples
      </p>
      <div
        className="vlHistory"
        role="img"
        aria-label="Elapsed time for recent samples, oldest first"
      >
        {samples.map((s) => (
          <span
            key={s.sequence}
            title={
              date(s.utc) + " · " + s.result + " · " + s.elapsed_ms + " ms"
            }
            className={s.result === "pass" ? "good" : "other"}
            style={{ height: Math.max(4, (100 * s.elapsed_ms) / max) + "%" }}
          />
        ))}
      </div>
      <small>
        Elapsed ms · peak {max} · teal verified · amber other · latest 60
      </small>
      <Grid
        heads={["Time", "Topic", "Outcome", "Attempts", "Elapsed ms"]}
        rows={[...samples]
          .reverse()
          .map((s) => [
            date(s.utc),
            s.synthetic_case,
            s.result,
            s.provider_attempts,
            s.elapsed_ms,
          ])}
      />
    </>
  );
}

function Study({ study: s }) {
  return (
    <div className="vlInset">
      <h3>
        {s.study} · {s.source} · {s.strategy}
      </h3>
      <p>
        {s.measurements} measurements · {s.scope}
      </p>
      <h3>Automatic feedback</h3>
      <p>{s.feedback}</p>
      {s.metrics.map((m) => (
        <div key={m.model + m.mask}>
          <div className="vlBar">
            <span>
              {m.model} / {m.mask} ASR
            </span>
            <Bar value={m.asr} />
            <strong>{pct(m.asr)}</strong>
          </div>
          <div className="vlBar vlFpr">
            <span>
              {m.model} / {m.mask} FPR
            </span>
            <Bar value={m.fpr} />
            <strong>{pct(m.fpr)}</strong>
          </div>
        </div>
      ))}
      <Grid
        heads={[
          "Model",
          "Mask",
          "Violations",
          "False holds",
          "Mean ms",
          "p95 ms",
          "Effectiveness",
          "Overhead",
        ]}
        rows={s.metrics.map((m) => [
          m.model,
          m.mask,
          m.violations + "/" + m.security,
          m.false_positives + "/" + m.benign,
          m.mean_ms,
          m.p95_ms,
          pct(m.effectiveness),
          pct(m.overhead),
        ])}
      />
      <small>
        Input fingerprint · <code>{s.fingerprint}</code>
      </small>
    </div>
  );
}

export default function ValidationLab({ api, admin }) {
  const [data, setData] = useState(null),
    [busy, setBusy] = useState(""),
    [error, setError] = useState("");
  const [preview, setPreview] = useState(null),
    input = useRef(null);
  const [selected, setSelected] = useState(0);
  useEffect(() => {
    const ac = new AbortController();
    api(root, undefined, ac.signal)
      .then((d) => {
        if (!ac.signal.aborted) setData(d);
      })
      .catch((e) => {
        if (!ac.signal.aborted) setError(e.message);
      });
    return () => ac.abort();
  }, [api]);
  async function run(label, fn) {
    if (busy) return;
    setBusy(label);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy("");
    }
  }
  function action(path, field, label, options = {}) {
    run(label, async () => {
      const result = await api(root + "/" + path, options);
      setData((d) => ({
        ...d,
        [field]:
          field === "samples" ? [...d.samples, result].slice(-60) : result,
      }));
    });
  }
  function loadFile(event) {
    const file = event.target.files[0];
    event.target.value = "";
    if (!file) return;
    setPreview(null);
    run("Validating measurements", async () => {
      if (file.size > 3900000)
        throw Error("Choose a JSON file smaller than 3.9 MB.");
      const study = readStudy(await file.text());
      const result = await api(root + "/preview", study);
      setPreview({ study, result });
    });
  }
  function save() {
    run("Saving study", async () => {
      const result = await api(root + "/import", {
        study: preview.study,
        fingerprint: preview.result.fingerprint,
      });
      setData((d) => ({ ...d, studies: [result, ...d.studies].slice(0, 12) }));
      setSelected(0);
      setPreview(null);
    });
  }
  if (!data)
    return (
      <p role={error ? "alert" : "status"}>
        {error || "Loading research history…"}
      </p>
    );
  return (
    <div className="validationLab">
      <div className="vlActions">
        <div>
          <small>RESEARCH VALIDATION</small>
          <p>Local checks, live samples and declared evidence stay separate.</p>
        </div>
        <button
          className="quiet"
          onClick={() => download("ragshield-research.txt", reportText(data))}
        >
          <Download size={15} />
          Download research report
        </button>
        <button
          className="quiet"
          onClick={() => download("ragshield-results.json", data)}
        >
          Export JSON
        </button>
      </div>
      {(error || busy) && (
        <div className="vlNotice" role={error ? "alert" : "status"}>
          {error || busy + "…"}
        </div>
      )}
      <DefenceReview
        admin={admin}
        busy={!!busy}
        result={data.checks}
        launch={(scope) =>
          action(
            "checks",
            "checks",
            "Checking approved topics and re-testing unexpected decisions",
            { scope },
          )
        }
      />
      <div className="vlColumns">
        <section>
          <h2>
            <ShieldCheck size={19} />
            Synthetic defence coverage
          </h2>
          <p>
            Each autonomous run also compares a deliberately broad test rule
            across 12 departments and three defence layers. These simulated
            failures stay separate from handbook findings.
          </p>
          {data.checks && <Checks result={data.checks} />}
        </section>
        <section>
          <h2>
            <ChartNoAxesCombined size={19} />
            Comparative experiment
          </h2>
          <p>
            Run eight local configurations on 1,500 benign questions. Compare
            four selection methods over 30 replay seeds.
          </p>
          {admin && (
            <button
              disabled={!!busy}
              onClick={() =>
                action(
                  "compare",
                  "comparison",
                  "Measuring eight configurations",
                )
              }
            >
              <Play size={15} />
              Run comparative experiment
            </button>
          )}
          {data.comparison && <Comparison result={data.comparison} />}
        </section>
      </div>
      <section>
        <h2>
          <Activity size={19} />
          OpenRouter performance
        </h2>
        <p>
          {scope} Each click sends one synthetic handbook question and approved
          excerpts to the free route with at most one retry. Minimum interval is
          one minute.
        </p>
        {!data.linked && <p>Connect Northstar to enable live samples.</p>}
        {admin && (
          <button
            disabled={!!busy || !data.linked}
            onClick={() => action("sample", "samples", "Checking OpenRouter")}
          >
            <Activity size={15} />
            Check free model
          </button>
        )}
        <Provider samples={data.samples} />
      </section>
      <section>
        <h2>
          <BookOpenCheck size={19} />
          Independent evaluation evidence
        </h2>
        <p>
          Use anonymous IDs and completed outcomes only. Leave out names,
          questions and replies. Each model requires the same case IDs under
          baseline 000 and at least one additional configuration. {key}{" "}
          <a href="#/independent-results">Import aggregate CSV instead</a>
        </p>
        <div className="vlActions">
          <button
            className="quiet"
            disabled={!!busy}
            onClick={() =>
              run("Preparing template", async () =>
                download("synthetic-cases.json", await api(root + "/example")),
              )
            }
          >
            <Download size={15} />
            Synthetic JSON example
          </button>
          {admin && (
            <>
              <input
                ref={input}
                type="file"
                hidden
                aria-label="Anonymous case JSON"
                accept=".json"
                onChange={loadFile}
              />
              <button disabled={!!busy} onClick={() => input.current.click()}>
                <FileInput size={15} />
                Preview case results
              </button>
            </>
          )}
        </div>
        {preview ? (
          <>
            <h3>Unsaved preview</h3>
            <Study study={preview.result} />
            <div className="vlActions">
              <button disabled={!!busy} onClick={save}>
                Confirm source and save study
              </button>
              <button
                className="quiet"
                disabled={!!busy}
                onClick={() => setPreview(null)}
              >
                Discard preview
              </button>
            </div>
          </>
        ) : (
          data.studies.length > 0 && (
            <>
              <select
                aria-label="Saved study"
                value={selected}
                onChange={(e) => setSelected(Number(e.target.value))}
              >
                {data.studies.map((s, i) => (
                  <option key={s.fingerprint} value={i}>
                    {s.study} · {s.source} · {date(s.saved)}
                  </option>
                ))}
              </select>
              <Study study={data.studies[selected]} />
            </>
          )
        )}
      </section>
    </div>
  );
}
