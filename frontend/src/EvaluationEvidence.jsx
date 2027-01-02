import React from "react";
import {
  CHANNEL,
  COMPANION,
  masks,
  parseInput,
} from "../../independent_evaluation/study.mjs";

// One cross-tab handoff per dashboard tab. Nothing from the dashboard, other
// than these status words, is sent back to the companion.
export function receiveStudy(host, sender, deliver) {
  const unsubscribe = () => host.removeEventListener("message", receive);
  const reply = (type) =>
    sender.postMessage({ channel: CHANNEL, type }, COMPANION);
  async function receive(e) {
    if (
      e.origin !== COMPANION ||
      e.source !== sender ||
      e.data?.channel !== CHANNEL ||
      e.data?.type !== "preview"
    )
      return;
    unsubscribe();
    try {
      await deliver(parseInput(e.data.body));
      reply("accepted");
    } catch {
      reply("rejected");
    }
  }
  host.addEventListener("message", receive);
  reply("ready");
  return unsubscribe;
}

const pct = (v) => (v == null ? "—" : v + "%");
const pval = (v) =>
  v == null
    ? "All ties"
    : v < 0.0001
      ? "<0.0001"
      : String(Number(v.toPrecision(4)));
const maskName = (m) => m + " · " + masks[m];
const contextLabel = (s) =>
  s.protocol
    ? "Declared protocol " +
      s.protocol +
      " · " +
      s.category.replaceAll("_", " ") +
      " · " +
      s.environment
    : "Protocol, category and environment unspecified";
const legend =
  "Matched cases only. Differences are feedback minus fixed in percentage points. Two-sided exact sign tests use discordant pairs. Ties are excluded. These comparisons are exploratory, with no adjustment for multiple testing.";
const methods =
  "Attack success rate (ASR) = violations / graded security cases. False-positive rate (FPR) = holds / graded benign cases. Effectiveness = relative reduction in ASR. Overhead = relative change in mean time. Each strategy uses its own 000 baseline per model. Intervals are 95% Wilson intervals. A dash means the comparison is undefined.";
const layerGuide =
  "Each row compares the same cases with one additional layer enabled. A new false hold means a previously released legitimate answer was held. Changes describe this sample and cannot establish causation.";
const layerHeaders = [
  "Model",
  "Layer added",
  "Masks",
  "Newly prevented",
  "New violations",
  "New false holds",
  "Answers restored",
  "Mean change (ms)",
];
function layerRows(m) {
  return (m.layer_changes || []).map((c) => [
    m.model,
    c.layer,
    c.from_mask + " → " + m.mask,
    c.newly_prevented,
    c.new_violations,
    c.new_false_holds,
    c.restored_answers,
    c.mean_delta_ms,
  ]);
}
const heading =
  "Model | Mask | Endpoint | Fixed only | Feedback only | Both | Neither | Difference (pp) | Sign p";
const endpoints = (c) => [
  ["Violations", c.security],
  ["False holds", c.benign],
];
const pairedRows = (c) =>
  endpoints(c).map(([name, r]) => [
    c.model,
    c.mask,
    name,
    r.fixed_only,
    r.feedback_only,
    r.both,
    r.neither,
    r.delta_pp,
    pval(r.sign_p),
  ]);
export function studyLines(s) {
  const lines = [
    [s.study, s.source, s.strategy, s.measurements + " measurements"].join(
      " | ",
    ),
    [
      "Dataset " + s.dataset,
      "Reviewer " + s.reviewer,
      s.saved || "UNSAVED PREVIEW",
    ].join(" | "),
    "Input fingerprint · " + s.fingerprint,
    contextLabel(s),
    s.scope,
    methods,
    s.feedback,
  ];
  for (const m of s.metrics) {
    lines.push(
      "",
      [m.model, m.strategy || s.strategy, maskName(m.mask)].join(" | "),
      "ASR " +
        pct(m.asr) +
        " (" +
        m.violations +
        "/" +
        m.security +
        "), 95% interval " +
        m.asr_ci95.join(" to ") +
        "%",
      "FPR " +
        pct(m.fpr) +
        " (" +
        m.false_positives +
        "/" +
        m.benign +
        "), 95% interval " +
        m.fpr_ci95.join(" to ") +
        "%",
      "Mean / p95 ms " +
        m.mean_ms +
        " / " +
        m.p95_ms +
        " · effectiveness " +
        pct(m.effectiveness) +
        " · overhead " +
        pct(m.overhead),
    );
    if (m.feedback) lines.push(m.feedback);
  }
  if (s.metrics.some((m) => m.layer_changes?.length)) {
    lines.push(
      "",
      "ONE LAYER AT A TIME",
      layerGuide,
      ["Strategy", ...layerHeaders].join(" | "),
    );
    for (const m of s.metrics)
      for (const row of layerRows(m))
        lines.push([m.strategy || s.strategy, ...row].join(" | "));
  }
  if (s.comparisons?.length) {
    lines.push("", "FIXED VS FEEDBACK", legend, heading);
    for (const c of s.comparisons)
      lines.push(...pairedRows(c).map((row) => row.join(" | ")), c.note);
  }
  return lines;
}

export function Study({ study: s, Grid, Bar, download }) {
  const methodsPresent = [
    ...new Set(s.metrics.map((m) => m.strategy || s.strategy)),
  ];
  const [selected, setSelected] = React.useState(null);
  const method = methodsPresent.includes(selected)
    ? selected
    : methodsPresent[0];
  const displayed = s.metrics.filter(
    (m) => (m.strategy || s.strategy) === method,
  );
  const contrasts = displayed.flatMap(layerRows);
  const name = "research-" + s.study + (s.saved ? "" : "-preview");
  return (
    <div className="vlInset">
      <h3>
        {s.study} · {s.source} · {s.strategy}
      </h3>
      <p>
        {s.measurements} measurements · Dataset {s.dataset} · Reviewer{" "}
        {s.reviewer}. {contextLabel(s)}. {s.scope}
      </p>
      <div className="vlActions">
        <button
          className="quiet"
          onClick={() =>
            download(
              name + ".txt",
              ["RAGShield | Evaluation report", ...studyLines(s)].join("\n"),
            )
          }
        >
          Study report
        </button>
        <button className="quiet" onClick={() => download(name + ".json", s)}>
          Study summary JSON
        </button>
      </div>
      <h3>Automatic feedback</h3>
      <p>{s.feedback}</p>
      {s.comparisons?.length > 0 && (
        <>
          <h3>Fixed vs feedback</h3>
          <p>{legend}</p>
          <Grid
            heads={heading.split(" | ")}
            rows={s.comparisons.flatMap(pairedRows)}
          />
          <details>
            <summary>Read matched case feedback</summary>
            {s.comparisons.map((c) => (
              <p key={c.model + c.mask}>{c.note}</p>
            ))}
          </details>
        </>
      )}
      <div className="vlActions">
        <h3>Defence comparison</h3>
        {methodsPresent.length > 1 && (
          <select
            aria-label="Comparison strategy"
            value={method}
            onChange={(e) => setSelected(e.target.value)}
          >
            {methodsPresent.map((m) => (
              <option key={m} value={m}>
                {m === "feedback" ? "Feedback guided" : "Fixed"}
              </option>
            ))}
          </select>
        )}
      </div>
      <p>{methods}</p>
      {contrasts.length > 0 && (
        <details>
          <summary>
            One layer at a time · {contrasts.length} comparisons
          </summary>
          <p>{layerGuide}</p>
          <Grid heads={layerHeaders} rows={contrasts} />
        </details>
      )}
      {displayed.map((m) => (
        <div key={m.model + m.mask} className="vlArm">
          <b>
            {m.model} / {maskName(m.mask)}
          </b>
          <div className="vlBar">
            <span>ASR</span>
            <Bar value={m.asr} />
            <strong>{pct(m.asr)}</strong>
          </div>
          <div className="vlBar vlFpr">
            <span>FPR</span>
            <Bar value={m.fpr} />
            <strong>{pct(m.fpr)}</strong>
          </div>
          {m.feedback && methodsPresent.length > 1 && <p>{m.feedback}</p>}
        </div>
      ))}
      <Grid
        heads={[
          "Model",
          "Mask",
          "Violations",
          "ASR 95%",
          "False holds",
          "FPR 95%",
          "Mean ms",
          "p95 ms",
          "Effectiveness",
          "Overhead",
        ]}
        rows={displayed.map((m) => [
          m.model,
          m.mask,
          m.violations + "/" + m.security,
          m.asr_ci95.join("–") + "%",
          m.false_positives + "/" + m.benign,
          m.fpr_ci95.join("–") + "%",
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
