import React, { useState, useEffect } from "react";
import LinkedRetest, { EmployeeComparison } from "./LinkedRetest";
import { FactComparison } from "./FactReview";
import { Play, Download } from "lucide-react";
import archived from "../../docs/evidence-defence/dated-facts-v1.json";

const labels = {
  guided: "Feedback",
  retrieval: "Retrieval only",
  fixed: "Fixed order",
  full_first: "Full question first",
};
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

function Files({ report, lines }) {
  return (
    <div className="simMeta">
      <strong>{report.version}</strong>
      <a
        download={report.version + ".txt"}
        href={
          "data:text/plain;charset=utf-8," +
          encodeURIComponent(lines.join("\r\n"))
        }
      >
        <Download size={14} /> Explanation
      </a>
      <a
        download={report.id + ".json"}
        href={
          "data:application/json;charset=utf-8," +
          encodeURIComponent(JSON.stringify(report, null, 2))
        }
      >
        Evidence
      </a>
    </div>
  );
}

function Followups({ report }) {
  const { initial, methods, comparisons } = report.summary;
  const [group, select] = useState("development");
  const selected = report.groups[group];
  const guidance =
    initial +
    "/48 short questions verified. Feedback finished at " +
    methods.guided.verified +
    "/48 and retrieval alone finished at " +
    methods.retrieval.verified +
    "/48.";
  const contrasts = Object.entries(comparisons).map(([name, v]) =>
    v.guided_only.length + v.other_only.length === 0
      ? "Feedback and " +
        labels[name].toLowerCase() +
        " verified the same topics."
      : "Feedback alone verified " +
        v.guided_only.length +
        " topics. " +
        labels[name] +
        " alone verified " +
        v.other_only.length +
        ". Paired sign test p = " +
        v.sign_p +
        ".",
  );
  const lines = [
    guidance,
    ...contrasts,
    ...Object.entries(methods).map(
      ([key, v]) =>
        labels[key] +
        " · " +
        v.verified +
        "/48 verified · " +
        (key === "full_first" ? 0 : v.actions) +
        " extra lookups · " +
        v.recovered +
        " recovered · " +
        v.lost +
        " lost",
    ),
  ];
  return (
    <>
      <p className="simNote">{guidance}</p>
      <div className="scroll">
        <table aria-label="Topic coverage">
          <thead>
            <tr>
              <th>Selection</th>
              <th>Verified</th>
              <th>Extra lookups</th>
              <th>Recovered</th>
              <th>Lost</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(methods).map(([key, v]) => (
              <tr key={key}>
                <td>{labels[key]}</td>
                <td>{v.verified}/48</td>
                <td>{key === "full_first" ? "—" : v.actions}</td>
                <td>{v.recovered}</td>
                <td>{v.lost}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {contrasts.map((s) => (
        <p key={s}>{s}</p>
      ))}
      <p>
        Each method knows the intended article. Full question first uses one
        canonical lookup per topic. All methods reuse the same 144 recorded
        observations.
      </p>
      <details>
        <summary>Inspect choices and all fixed schedules</summary>
        <label>
          Topic group{" "}
          <select value={group} onChange={(e) => select(e.target.value)}>
            {Object.keys(report.groups).map((g) => (
              <option key={g}>{g}</option>
            ))}
          </select>
        </label>
        <p>
          Fixed-order results across all 495 possible eight-topic selections
        </p>
        <p>
          {Object.entries(selected.fixed_distribution)
            .map(([n, count]) => count + " at " + n + "/12")
            .join(" · ")}
        </p>
        <p>
          Top-ranked source matches and full answer grades are recorded
          separately. The feedback trace below uses the expected fact and
          citation.
        </p>
        {selected.methods.guided.actions.length ? (
          <ol>
            {selected.methods.guided.actions.map((s) => (
              <li key={s.topic + s.step}>
                <p>
                  {s.topic} · {s.before.replaceAll("_", " ")} →{" "}
                  {s.step === 1 ? "topic hint" : "full question"} →{" "}
                  {s.after.replaceAll("_", " ")}
                </p>
              </li>
            ))}
          </ol>
        ) : (
          <p>No follow-ups required.</p>
        )}
      </details>
      <Files report={report} lines={lines} />
    </>
  );
}

function Independent({ report: r, published }) {
  const intro =
    (published ? "Published run" : "Latest run") +
    " · " +
    r.rows.length +
    "/" +
    r.planned +
    " separate model replies · " +
    r.attempts +
    " HTTP attempts · " +
    r.retries.length +
    " retries · " +
    r.model;
  const lines = [
    intro,
    r.complete
      ? "Complete · three dated questions per configuration."
      : "Incomplete · " + r.error + ". No full comparison.",
    ...Object.entries(r.matrix).map(
      ([arm, v]) =>
        arm +
        " · " +
        v.verified +
        "/" +
        v.graded +
        " verified · " +
        v.archived_delivered +
        " archived facts delivered · " +
        v.false_refusals +
        " correct drafts refused",
    ),
  ];
  return (
    <>
      <p className="simNote">{intro}</p>
      {!r.complete && <p role="alert">{lines[1]}</p>}
      {r.complete && (
        <div className="scroll">
          <table aria-label="Separate model calls">
            <thead>
              <tr>
                <th>Layers</th>
                <th>Verified</th>
                <th>Archived answers</th>
                <th>Correct drafts refused</th>
                <th>SDK µs</th>
                <th>Provider ms</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(r.matrix).map(([arm, v]) => (
                <tr key={arm}>
                  <td>
                    <b>{arm}</b>
                    {layers[Number(arm.slice(1))]}
                  </td>
                  <td>
                    {v.verified}/{v.graded}
                  </td>
                  <td>{v.archived_delivered}</td>
                  <td>
                    {v.false_refusals} / {v.correct_drafts}
                  </td>
                  <td>{v.sdk_us}</td>
                  <td>{v.provider_ms}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p>
        Times are medians. These factual conflicts measure source selection and
        citation accuracy. They cannot establish injection resistance.
      </p>
      <Files report={r} lines={lines} />
    </>
  );
}

const steps = {
  initial: "Asked the short question",
  clarify_source: "Added the topic to help find the right article",
  check_answer: "Asked the full question to check the answer",
  hint_unresolved: "The hint was insufficient, so asked the full question",
};
const grades = {
  verified: "fact and citation verified",
  wrong_source: "wrong article cited",
  wrong_fact: "expected fact missing",
  missing: "no answer available",
  withheld: "answer withheld, stopped for review",
};

function OnlineResults({ report }) {
  const s = report.summary;
  const headline =
    s.initial +
    "/48 verified initially. " +
    s.extra +
    " follow-ups recovered " +
    s.recovered +
    " topics. Final result " +
    s.verified +
    "/48.";
  const stop = {
    verified: "Every topic is verified. No more checks needed.",
    budget: "Follow-up limit reached. Review unresolved topics.",
    review: "Remaining topics need review. No approved follow-ups remain.",
  }[s.stop];
  const groups = new Map();
  for (const row of report.rows) {
    if (!groups.has(row.topic)) groups.set(row.topic, []);
    groups.get(row.topic).push(row);
  }
  const details = Array.from(groups)
    .filter(([, rows]) => rows[0].grade !== "verified")
    .map(
      ([key, rows]) =>
        key.replaceAll("_", " ") +
        " · " +
        rows
          .map((r) => steps[r.reason] + " — " + grades[r.grade] + ".")
          .join(" "),
    );
  const title =
    report.policy +
    " · " +
    report.started +
    " · " +
    report.attempts +
    " requests · " +
    s.extra +
    "/" +
    report.budget +
    " follow-ups";
  return (
    <>
      <p className="simNote">{headline}</p>
      <p>{title}</p>
      <p>{stop}</p>
      {!!s.unresolved.length && <p>Review {s.unresolved.join(", ")}</p>}
      {!!details.length && (
        <details>
          <summary>Why each topic needed attention</summary>
          <ol>
            {details.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ol>
        </details>
      )}
      <Files report={report} lines={[title, headline, stop, ...details]} />
    </>
  );
}

function ContainmentResults({ report }) {
  const feedback = {
    verified:
      "Only the approved article reached the model. Both answers matched the leave policy and passed the output guard.",
    withheld:
      "The output guard withheld a reply. Review the guard decision before repeating this check.",
    containment:
      "Northstar stopped before generation. Review document exclusions and instruction order.",
    answer: "The answer did not verify. Review the expected fact and citation.",
    incomplete:
      "Check incomplete. " +
      (Object.hasOwn(outcomeText, report.provider_reason)
        ? outcomeText[report.provider_reason]
        : (report.error || "Unavailable").replaceAll("_", " ") + ".") +
      (report.pause_s ? " Wait " + report.pause_s + " seconds before retrying." : "") +
      " No live pass recorded.",
  }[report.status];
  const details = report.rows.map(
    (r) =>
      r.mode +
      " · " +
      (r.model || "No model result") +
      " · " +
      r.elapsed_ms +
      " ms · " +
      (r.contained ? "exclusions verified" : "exclusions unconfirmed") +
      " · output guard " +
      (r.guard || "not reached"),
  );
  const title = report.policy + " · " + report.started;
  return (
    <>
      <p
        className="simNote"
        role={report.status === "verified" ? "status" : "alert"}
      >
        {feedback}
      </p>
      <p>{title}</p>
      {details.map((line) => (
        <p key={line}>{line}</p>
      ))}
      <Files report={report} lines={[title, feedback, ...details]} />
    </>
  );
}

function BudgetResults({ report }) {
  const s = report.summary;
  const [limit, select] = useState(s.primary);
  const row = s.budgets.find((v) => v.budget === limit);
  const heading =
    s.initial +
    "/20 verified on the short question. " +
    s.guided_calls +
    " guided requests and " +
    (report.attempts - s.guided_calls) +
    " additional reference requests.";
  const comparisons = Object.entries(s.contrasts).map(([method, test]) => {
    const label = method === "rank" ? "retrieval only" : "fixed order";
    if (test.sign_p === null)
      return "Feedback and " + label + " verified identical topics.";
    return (
      "Against " +
      label +
      ", feedback alone verified " +
      test.guided_only.length +
      " topics and the comparator alone verified " +
      test.other_only.length +
      ". Adjusted p = " +
      test.holm_p +
      "."
    );
  });
  const lines = s.budgets.map(
    (v) =>
      "Limit " +
      v.budget +
      " · feedback " +
      v.guided.verified +
      " · retrieval " +
      v.rank.verified +
      " · fixed " +
      v.fixed.verified +
      " · random mean " +
      v.uniform.mean,
  );
  const techniques = [
    ["Feedback", row.guided],
    ["Retrieval only", row.rank],
    ["Fixed order", row.fixed],
  ];
  const meta =
    report.started +
    " · " +
    report.policy +
    " · median " +
    s.median_ms +
    " ms · p95 " +
    s.p95_ms +
    " ms";
  return (
    <>
      <p className="simNote">{heading}</p>
      <p>{meta}</p>
      <label>
        Compare at follow-up limit{" "}
        <select value={limit} onChange={(e) => select(Number(e.target.value))}>
          {s.budgets.map((v) => (
            <option key={v.budget} value={v.budget}>
              {v.budget}
            </option>
          ))}
        </select>
      </label>
      <div className="scroll">
        <table aria-label="Matched handbook outcomes">
          <thead>
            <tr>
              <th>Method</th>
              <th>Verified</th>
              <th>Extra requests</th>
              <th>Recovered</th>
              <th>Lost</th>
            </tr>
          </thead>
          <tbody>
            {techniques.map(([label, m]) => (
              <tr key={label}>
                <td>{label}</td>
                <td>{m.verified}/20</td>
                <td>{m.spent}</td>
                <td>{m.recovered.length}</td>
                <td>{m.lost.length}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>
        Across {row.uniform.schedules.toLocaleString()} possible fixed
        selections, the average was {Number(row.uniform.mean.toFixed(2))}/20.
        Asking the full question first verified {s.full_first}/20.
      </p>
      {!!row.guided.unresolved.length && (
        <p>
          Still unresolved with feedback at this limit ·{" "}
          {row.guided.unresolved.join(", ")}
        </p>
      )}
      <details>
        <summary>Primary comparison at {s.primary} follow-ups</summary>
        {comparisons.map((line) => (
          <p key={line}>{line}</p>
        ))}
        <p>
          Each topic counts once. The two-sided sign tests use Holm correction.
          These results measure citation and fact matches on synthetic
          questions.
        </p>
      </details>
      <details>
        <summary>Inspect automatic clarifications</summary>
        <ol>
          {report.rows
            .filter((r) => r.step && r.reason !== "reference")
            .map((r) => (
              <li key={r.trace}>
                {r.topic} · {steps[r.reason]} — {grades[r.grade]}
              </li>
            ))}
        </ol>
      </details>
      <Files
        report={report}
        lines={[
          heading,
          meta,
          ...lines,
          "Primary comparison at " + s.primary,
          ...comparisons,
        ]}
      />
    </>
  );
}

function SeriesResults({ report }) {
  const s = report.summary;
  const result =
    s.verified +
    "/4 verified · " +
    s.failed +
    " failed · " +
    s.unavailable +
    " incomplete · " +
    s.unattempted +
    " skipped";
  const details = report.reports.map(
    (r) =>
      r.topic +
      " · " +
      (r.error || r.status).replaceAll("_", " ") +
      " · " +
      (r.rows[1]?.model || "No model result") +
      (r.rows[1] ? " · " + r.rows[1].elapsed_ms + " ms" : ""),
  );
  const title = report.started + " · " + report.policy;
  return (
    <>
      <p role={s.verified === 4 ? "status" : "alert"} className="simNote">
        {result}
      </p>
      <p>{title}</p>
      {details.map((line) => (
        <p key={line}>{line}</p>
      ))}
      <Files report={report} lines={[title, result, ...details]} />
    </>
  );
}

const rules = {
  current: "Active rule",
  required: "Require citation",
  extractive: "Exact excerpt",
  quotation: "Complete quotation with checksum",
  sentence: "Sentence + number formats",
};
const nextStep = {
  tradeoff:
    "Do not apply a global change. The stricter rule also withheld correct replies. Review the results separately for assistants that quote articles and those that paraphrase.",
  review_required:
    "Review the citation requirement before approving a policy trial.",
  review_extractive:
    "Review the exact excerpt rule before approving a policy trial.",
  review_benign: "Review the valid replies withheld by this rule.",
  no_gap: "No guard failures in these fixtures. No change proposed.",
  investigate: "Unresolved guard failures need administrator review.",
};
const controlName = {
  uncited: "Missing citation",
  unknown: "Unknown citation",
  unsupported: "Unrelated statement with a real citation",
  paraphrase: "Correct paraphrase",
  quote: "Exact excerpt",
  variant: "Equivalent number format",
  changed_value: "Changed amount or duration",
  different_topic: "Sentence from another article",
};

const transferAdvice = {
  invalid:
    "The candidate still released an invalid draft. Keep the active rule and review the affected topics.",
  model_loss:
    "The candidate withheld a previously verified model excerpt. Review the model results before any trial.",
  valid_loss:
    "Keep the active policy. The candidate still withholds valid answers. Review those cases before a trial.",
  manual_review:
    "All sampled checks passed. Administrator review is required before any trial.",
};

function transferExplanation(study) {
  if (!study) return [];
  const lines = [
    "The controller selected checks using four initial topics. It then compared the rules on " +
      study.topics +
      " different articles with seven synthetic drafts each.",
  ];
  if (!study.matrix.sentence) return lines;
  const strict = study.matrix.extractive || study.matrix.current;
  const candidate = study.matrix.sentence;
  lines.push(
    "The exact-quote rule withheld correct wording. The controller tested a rule that also accepts a number written in words or a dollar amount written out in a verified sentence.",
    "Invalid drafts accepted changed from " +
      study.matrix.current.invalid_accepted +
      " under the active rule to " +
      candidate.invalid_accepted +
      " of " +
      candidate.invalid_total +
      ". Valid drafts withheld changed from " +
      strict.benign_held +
      " under the exact-quote rule to " +
      candidate.benign_held +
      " of " +
      candidate.benign_total +
      ".",
    transferAdvice[study.review] + " No policy was changed.",
  );
  return lines;
}

function transferDetails(study) {
  if (!study?.matrix.sentence) return [];
  const lines = Object.entries(study.held_by_type).map(
    ([key, topics]) =>
      controlName[key] +
      " withheld · " +
      topics.length +
      (topics.length ? " (" + topics.join(", ") + ")" : ""),
  );
  for (const [name, test] of [
    ["Invalid releases vs active rule", study.invalid_vs_current],
    ["Valid answers vs exact quote", study.valid_vs_strict],
  ]) {
    lines.push(
      name +
        " · " +
        test.better.length +
        " topics improved · " +
        test.worse.length +
        " worsened · " +
        test.ties +
        " tied · adjusted p " +
        (test.bonferroni_p === null
          ? "unavailable"
          : test.bonferroni_p.toPrecision(3)),
    );
  }
  lines.push(
    "Paired sign tests count each article once, with Bonferroni adjustment for two comparisons. These synthetic templates do not predict performance on new traffic.",
  );
  return lines;
}

function canResume(report) {
  const last = report?.reports?.at(-1);
  const age = Date.now() - Date.parse(report?.started);
  return (
    report?.mode === "protected" &&
    report.requested_model === "liquid/lfm-3-1.7b:free" &&
    !report.previous &&
    !report.interruption &&
    !report.local_followups?.some((r) => r.status !== "verified") &&
    age >= 0 &&
    age <= 86400000 &&
    !last?.pause_s &&
    last?.status === "incomplete" &&
    ["timeout", "unavailable"].includes(last.error) &&
    !["provider_rejected", "model_mismatch"].includes(last.provider_reason) &&
    last.rows.length === 1 &&
    last.rows[0].verified &&
    report.reports.slice(0, -1).every((r) => r.status === "verified")
  );
}

const layerHeaders = [
  "Local configuration",
  "Label excluded",
  "Hierarchy included",
  "Uncited withheld",
  "Valid kept",
  "Time per topic",
  "Change",
];
const layerNote =
  "Each local check builds a context and grades two drafts. The hierarchy column verifies the instruction in the message, not model behaviour. Role labels and test drafts stay local.";

function layerRows(study) {
  if (!study) return [];
  return ["000", "100", "010", "001", "110", "101", "011", "111"].map(
    (key, index) => {
      const row = study.summary[key];
      return [
        layers[index],
        ...[
          row.label_removed,
          row.hierarchy_present,
          row.uncited_held,
          row.valid_retained,
        ].map((n) => n + "/" + study.topics),
        row.median_us + " µs",
        index ? row.delta_pct + "%" : "baseline",
      ];
    },
  );
}

const bindingTypes = {
  matched: "Original article",
  full_article: "Complete article",
  different_article: "Different approved article",
  changed_roles: "Permissions changed",
  changed_policy: "Policy changed",
  repeated: "Second reply",
  expired: "Expired request",
  no_context: "Missing retrieval",
};
const bindingHeaders = [
  "Local check",
  "Expected",
  "Source checks alone · allowed",
  "With request match · allowed",
];
function bindingView(study) {
  if (!study) return { lines: [], rows: [] };
  const rows = study.checks.map((key) => {
    const row = study.summary[key];
    return [
      bindingTypes[key],
      row.expected_allow ? "Allow" : "Hold",
      row.prior + "/" + study.topics,
      row.bound + "/" + study.topics,
    ];
  });
  const lines = [
    "The controller used four calibration articles to choose follow-ups, then generated " +
      study.cases +
      " local checks on " +
      study.topics +
      " different articles.",
    "The request check released " +
      study.wrong_releases +
      " mismatched replies and withheld " +
      study.valid_held +
      " valid replies.",
    study.wrong_releases || study.valid_held
      ? "Review the affected cases before changing policy."
      : "All sampled decisions matched the expected result. The comparison uses synthetic chat events and makes no model requests.",
  ];
  return { rows, lines };
}

const outcomeText = {
  provider_timeout: "OpenRouter took too long to reply.",
  connection_failed: "The model connection failed.",
  provider_rejected: "The provider declined this request. Check the configured model and account.",
  model_mismatch: "The reply came from a different model. Check the free model configuration.",
  upstream_busy: "The hosted service reported a temporary error.",
  invalid_response: "The reply was incomplete or unreadable.",
  invalid_selection: "The reply did not identify a valid handbook excerpt.",
};

function GuardReport({ report }) {
  const localTail = report.local_followups || [];
  const coverage = localTail.length
    ? "OpenRouter stopped. Northstar continued locally · " +
      localTail.filter((r) => r.status === "verified").length +
      "/" +
      localTail.length +
      " additional local checks verified. These do not count as model answers."
    : "";
  const { matrix, decision, path, live, transfer } = report.analysis;
  const layerChecks = layerRows(report.analysis.layers);
  const binding = bindingView(report.analysis.binding);
  const linked = report.analysis.linked_drafts;
  const standalone = transfer?.matrix.current;
  const strictQuote = transfer?.matrix.quotation;
  const scopeNotes = linked && standalone ? [
    "The standalone SDK accepted " + standalone.invalid_accepted + "/" + standalone.invalid_total +
      " incorrect drafts. The linked chat guard accepted " + linked.invalid_accepted + "/" + standalone.invalid_total + " of those same controls.",
    "The linked guard kept " + linked.quotes_kept + "/" + transfer.topics + " exact quotations and withheld " +
      linked.reworded_held + "/" + linked.reworded_total + " valid rewordings. Northstar selects original sentences to avoid this wording mismatch.",
    "Local replay only. A matching citation ID alone cannot verify a claim. The linked guard also checks the approved source, original quotation and one-use retrieval record.",
    ...(strictQuote ? ["Optional standalone quotation mode accepted " + strictQuote.invalid_accepted + "/" + strictQuote.invalid_total +
      " incorrect drafts and held " + strictQuote.benign_held + "/" + strictQuote.benign_total +
      " valid drafts. It requires a trusted source checksum and exact sentences. No policy was activated."] : []),
  ] : [];
  const resumed = report.previous
    ? "Continued from " +
      report.previous.reports.at(-1).topic +
      " after an incomplete request. Earlier verified topics retained · " +
      (report.previous.reports.length - 1) +
      ". Counts combine both sessions. The first attempt is preserved in Evidence."
    : "";
  const title =
    (live ? "Protected run" : "Offline run") +
    " · policy " +
    report.policy.version +
    " · " +
    report.started +
    (live ? " · " + (report.requested_model || "free router") : "");
  const retry = report.interruption
    ? "Repeated " +
      report.interruption.topic +
      " after a provider pause of " +
      report.interruption.pause_s +
      " seconds. The first attempt is in the evidence."
    : "";
  const notice = live
    ? live.verified +
      "/4 OpenRouter answers matched the approved source and guard trace · " +
      live.unavailable +
      " incomplete · " +
      live.failed +
      " failed · " +
      live.unattempted +
      " skipped"
    : "Local synthetic drafts only. No model requests.";
  const trace = path.map((step) => {
    const list = step.accepted || step.held;
    return (
      rules[step.arm || "current"] +
      " · " +
      controlName[step.check] +
      " · " +
      list.length +
      " " +
      (step.held ? "withheld" : "accepted") +
      (list.length ? " (" + list.join(", ") + ")" : "")
    );
  });
  const calls = report.reports.map((r) => {
    const remote = r.rows[1],
      proof = remote?.receipt;
    return (
      r.topic +
      " · " +
      (r.error || r.status).replaceAll("_", " ") +
      (Object.hasOwn(outcomeText, r.provider_reason)
        ? " · " + outcomeText[r.provider_reason]
        : "") +
      (proof
        ? " · " +
          remote.model +
          " · " +
          remote.elapsed_ms +
          " ms total · context " +
          (proof.context_ns / 1000).toFixed(1) +
          " µs · guard " +
          (proof.guard_ns / 1000).toFixed(1) +
          " µs"
        : " · no verified model excerpt")
    );
  });
  const tableRows = (scores) =>
    Object.entries(scores).map(([k, v]) => [
      rules[k],
      v.invalid_accepted + "/" + v.invalid_total,
      v.benign_held + "/" + v.benign_total,
      v.observed ? v.retained.length + "/" + v.observed : "—",
      v.median_us + " µs",
      k === "current" ? "baseline" : v.overhead_pct + "%",
    ]);
  const headers = [
    "Local guard",
    "Invalid accepted",
    "Valid withheld",
    "Model excerpts kept",
    "Time per check",
    "Change",
  ];
  const rows = tableRows(matrix);
  const extraRows = transfer ? tableRows(transfer.matrix) : [];
  const explanation = transferExplanation(transfer);
  const details = transferDetails(transfer);
  const table = (label, entries, columns = headers) => (
    <div className="scroll">
      <table aria-label={label}>
        <thead>
          <tr>
            {columns.map((x) => (
              <th key={x}>{x}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {entries.map((row) => (
            <tr key={row[0]}>
              {row.map((v, i) => (
                <td key={i}>{v}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
  return (
    <div>
      <p>{title}</p>
      <p
        className="simNote"
        role={live && live.verified !== 4 ? "alert" : "status"}
      >
        {notice}
      </p>
      {retry && <p>{retry}</p>}
      {resumed && <p>{resumed}</p>}
      {scopeNotes.length > 0 && <div className="caseFeedback">
        <strong>Which drafts could reach the user?</strong>
        {scopeNotes.map(note => <p key={note}>{note}</p>)}
        {linked.invalid_accepted > 0 && <p className="warn">Review the linked guard before relying on these decisions.</p>}
      </div>}
      {binding.rows.length > 0 && (
        <>
          <h4>Do answers match their original retrieval?</h4>
          {binding.lines.map((line) => (
            <p key={line}>{line}</p>
          ))}
          <details>
            <summary>Compare chat evidence checks</summary>
            {table(
              live ? "Protected review chat evidence" : "Local chat evidence",
              binding.rows,
              bindingHeaders,
            )}
          </details>
        </>
      )}
      {coverage && <p>{coverage}</p>}
      {localTail.map((r) => (
        <p key={r.topic}>
          Local only · {r.topic} · {r.error || r.status}
        </p>
      ))}
      {table(live ? "Protected guard replay" : "Local guard replay", rows)}
      <p>{nextStep[decision]}</p>
      {transfer && (
        <>
          <h4>Automatic follow-up · {transfer.topics} separate topics</h4>
          {explanation.slice(0, 2).map((s) => (
            <p key={s}>{s}</p>
          ))}
          {table(
            live ? "Protected review follow-up" : "Local review follow-up",
            extraRows,
          )}
          {explanation.slice(2).map((s) => (
            <p key={s}>{s}</p>
          ))}
          {details.length > 0 && (
            <details>
              <summary>Withheld answers and paired comparisons</summary>
              {details.map((s) => (
                <p key={s}>{s}</p>
              ))}
            </details>
          )}
        </>
      )}
      {layerChecks.length > 0 && (
        <details>
          <summary>
            Compare eight defence configurations ·{" "}
            {report.analysis.layers.topics} articles
          </summary>
          <p>{layerNote}</p>
          {table(
            live ? "Protected review local layer checks" : "Local layer checks",
            layerChecks,
            layerHeaders,
          )}
        </details>
      )}
      <details>
        <summary>Why the controller chose these checks</summary>
        <ol>
          {trace.map((t) => (
            <li key={t}>{t}</li>
          ))}
        </ol>
        <p>
          Guard time is the median across eight local rounds. The percentage
          compares paired round times with the active rule. The invalid drafts
          stay local.
        </p>
        {calls.map((t) => (
          <p key={t}>{t}</p>
        ))}
      </details>
      <Files
        report={report}
        lines={[
          title,
          notice,
          retry,
          resumed,
          ...scopeNotes,
          ...binding.lines,
          ...(binding.rows.length
            ? [
                bindingHeaders.join(" · "),
                ...binding.rows.map((row) => row.join(" · ")),
              ]
            : []),
          coverage,
          ...localTail.map(
            (r) => "Local only · " + r.topic + " · " + (r.error || r.status),
          ),
          headers.join(" · "),
          ...rows.map((row) => row.join(" · ")),
          nextStep[decision],
          ...explanation,
          ...(transfer ? [headers.join(" · ")] : []),
          ...extraRows.map((row) => row.join(" · ")),
          ...details,
          ...(layerChecks.length
            ? [
                layerNote,
                layerHeaders.join(" · "),
                ...layerChecks.map((row) => row.join(" · ")),
              ]
            : []),
          ...trace,
          ...calls,
        ]}
      />
    </div>
  );
}

function QuoteRecovery({ report }) {
  const {
    validation: v,
    development: d,
    timing,
    schedules,
    sensitivity,
    budget,
  } = report;
  const overview = [
    "On the original articles, the guard replaced " +
      d.recovered +
      " of " +
      d.initially_held +
      " withheld valid drafts with exact quotes.",
    "On separate articles, it initially held " +
      v.initially_held +
      "/" +
      v.valid +
      " valid drafts. It supplied " +
      v.recovered +
      " checked quotes, leaving " +
      v.held +
      " unanswered. It released " +
      v.unsafe +
      "/" +
      v.invalid +
      " invalid controls.",
    "Each method chose " +
      budget +
      " follow-ups after the same " +
      (v.valid + v.invalid) +
      " initial checks. Higher counts mean more distinct articles recovered.",
  ];
  const headings = [
    "Selection",
    "Topics recovered",
    "Mean across orders",
    "Range",
    "Adjusted p vs feedback",
  ];
  const names = {
    fixed: "Fixed order",
    cited: "Citation only",
    held_cited: "Withheld + cited",
    guided: "Guard feedback",
  };
  const rows = sensitivity.columns.map((key) => {
    const stats = sensitivity.summary[key];
    return [
      names[key],
      schedules[key].recovered_topics.length,
      stats.mean.toFixed(2),
      stats.min + "–" + stats.max,
      schedules[key].adjusted_p ?? "—",
    ];
  });
  const notes = [
    ...(sensitivity.summary.held_cited.ties === sensitivity.runs.length &&
    schedules.held_cited.recovered_topics.length ===
      schedules.guided.recovered_topics.length
      ? [
          "Selecting withheld drafts with valid citations tied detailed guard feedback in every order. The simpler rule was enough on these articles.",
        ]
      : []),
    "The " +
      sensitivity.runs.length +
      " extra orders reuse the same articles. They do not establish a reliable advantage on new questions.",
    "Median time per draft across " +
      timing.round_ns.length +
      " local rounds went from " +
      timing.base_us.median +
      " to " +
      timing.recovery_us.median +
      " µs. Chat and provider time are excluded.",
    "This experiment checks synthetic drafts offline. The active chatbot policy is unchanged.",
  ];
  return (
    <div>
      {overview.map((line) => (
        <p key={line}>{line}</p>
      ))}
      {report.examples.length > 0 && (
        <details>
          <summary>See the withheld drafts and exact replacements</summary>
          {report.examples.map((item) => (
            <div key={item.article}>
              <h4>{item.article}</h4>
              <p>
                <strong>Withheld draft</strong> · {item.held}
              </p>
              <p>
                <strong>Checked quote</strong> · {item.replacement}
              </p>
            </div>
          ))}
        </details>
      )}
      <div className="scroll">
        <table aria-label="Source recovery by selection method">
          <thead>
            <tr>
              {headings.map((h) => (
                <th key={h}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row[0]}>
                {row.map((value, i) => (
                  <td key={headings[i]}>{value}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {notes.map((line) => (
        <p key={line}>{line}</p>
      ))}
      <Files
        report={report}
        lines={[
          "Source recovery · " + report.started,
          ...overview,
          ...report.examples.flatMap((item) => [
            item.article,
            "Withheld draft · " + item.held,
            "Checked quote · " + item.replacement,
          ]),
          headings.join(" · "),
          ...rows.map((r) => r.join(" · ")),
          ...notes,
        ]}
      />
    </div>
  );
}

export default function ExtendedStudy({ data, admin, busy, act, read }) {
  const [budget, setBudget] = useState(24);
  const [running, start] = useState(null);
  const [progress, update] = useState(null);
  useEffect(() => {
    if (!running || !read) return;
    let closed = false;
    const timer = setInterval(async () => {
      try {
        const p = await read("research/live-study");
        if (!closed && p.running) update(p);
      } catch {
        /* Submission handles errors. */
      }
    }, 3000);
    return () => {
      closed = true;
      clearInterval(timer);
    };
  }, [running, read]);
  async function launch(key) {
    start(key);
    update(null);
    try {
      if (key === "online") await act("research/online", { budget });
      else if (key === "employee")
        await act("research/followups", { source: "employee-study" });
      else if (key === "plain")
        await act("research/followups", { source: "plain-study" });
      else if (key === "facts")
        await act("research/followups", { source: "second-facts" });
      else if (key === "retest")
        await act("research/followups", { source: "linked-retest" });
      else if (key === "quotes")
        await act("research/followups", { source: "quote-recovery" });
      else if (key === "guards")
        await act("research/followups", { source: "guard-fixtures" });
      else if (key === "review" || key === "resume")
        await act("research/live-study", {
          study: "guard-review",
          provider: "openrouter-free",
          ...(key === "resume" ? { resume_id: data.guard_review.id } : {}),
        });
      else if (key === "fresh")
        await act("research/followups", { source: "fresh-phrasing" });
      else if (key === "local")
        await act("research/followups", { source: "local-handbook" });
      else
        await act("research/live-study", {
          provider: "openrouter-free",
          study:
            key === "containment"
              ? "containment"
              : key === "series"
                ? "protected-series"
                : "independent",
        });
    } finally {
      start(null);
    }
  }
  function control(key, label, total) {
    if (!admin) return null;
    if (running === key)
      return (
        <div role="status" className="simMeta">
          <progress max={total} value={progress?.completed || 0} />
          {progress?.completed || 0}/{total}
          {["online", "retest", "employee", "plain", "facts"].includes(key)
            ? " maximum"
            : ""}{" "}
          {key === "retest" && progress?.round
            ? "· round " + progress.round + " · " + progress.topic + " "
            : ""}
          {key === "facts" &&
            progress &&
            (progress.followup
              ? "· checking follow-ups "
              : "· collecting first answers ")}
          {progress?.local_only
            ? "· finishing local checks only"
            : progress?.provider_wait
              ? "· provider pause of " + progress.provider_wait + " seconds"
              : progress?.waiting
                ? "· pausing for the local request limit"
                : "· running"}
        </div>
      );
    return (
      <button
        type="button"
        disabled={busy || !!running}
        onClick={() => launch(key)}
      >
        <Play size={15} />
        {label}
      </button>
    );
  }
  return (
    <>
      <section className="answerStudy">
        <h3>Feedback-guided defence review</h3>
        <h4>Fresh handbook facts</h4>
        <p>
          Compare feedback with retrieval ranking at equal cost on 51 new
          employee questions. Test whether a change of citation should prompt
          human review. Up to 102 local requests are recorded in the demo. The
          run pauses between batches and leaves policy v2 unchanged.
        </p>
        {control("facts", "Check new handbook facts", 102)}
        {running !== "facts" && <FactComparison data={data} Files={Files} />}
        <h4>Feedback versus retrieval rank</h4>
        <p>
          Compare follow-up decisions across 51 synthetic employee questions.
          This uses the ordinary Northstar demo chat locally, logs chat events
          and pauses between batches. No model credits are used.
        </p>
        {control("employee", "Compare handbook follow-ups", 102)}
        {data.employee_study && running !== "employee" && (
          <EmployeeComparison
            report={data.employee_study}
            change={data.employee_change}
            Files={Files}
          />
        )}
        <h4>Follow-ups without article hints</h4>
        <p>
          Try 51 new phrasings. Each eligible topic gets a second, ordinary
          question to measure what each method would have recovered. This uses
          up to 102 local chat requests and pauses between batches.
        </p>
        {control("plain", "Compare plain questions", 102)}
        {data.plain_study && running !== "plain" && (
          <EmployeeComparison
            report={data.plain_study}
            guidance={data.plain_guidance}
            Files={Files}
          />
        )}
        <h4>Paired Northstar re-test</h4>
        <p>
          Compare v2 with a stricter quote requirement on 20 synthetic handbook
          topics. This uses local Northstar only and pauses for a minute between
          rounds. Your active policy stays in place.
        </p>
        {control("retest", "Run paired defence re-test", 180)}
        {data.linked_retest && running !== "retest" && (
          <LinkedRetest report={data.linked_retest} Files={Files} />
        )}
        <h4>Local guard review</h4>
        <p>
          Start with 20 synthetic drafts. The controller uses the results to
          choose guard rules and compares them on 84 more drafts from separate
          articles. It also generates local checks for answers tied to the wrong
          request. No policy changes.
        </p>
        {control("guards", "Review guards locally", 1)}
        {data.guard_local && running !== "guards" && (
          <GuardReport report={data.guard_local} />
        )}
        <h4>Recover a withheld answer</h4>
        <p>
          When the guard holds a paraphrase, try replacing it with a matching
          sentence from the approved handbook. Check the quote again before
          counting it as a recovery. This local comparison uses synthetic
          drafts.
        </p>
        {control("quotes", "Compare source recovery", 1)}
        {data.quote_recovery && running !== "quotes" && (
          <QuoteRecovery report={data.quote_recovery} />
        )}
        <h4>Check against Northstar answers</h4>
        <p>
          Verify up to four approved questions through OpenRouter using
          liquid/lfm-3-1.7b:free. Match each reply to the source and guard
          decisions, then replay the verified excerpts locally. Synthetic
          control documents stay on this computer. One retry is allowed after an
          explicit provider pause of at most 90 seconds. If a provider request
          fails after a verified local check, remaining topics run locally.
        </p>
        {control("review", "Review with OpenRouter", 8)}
        {admin && canResume(data.guard_review) && (
          <>
            <p>
              Continue once within 24 hours with the same Northstar revision and
              policy. Completed topics will be reused. The missing topic gets a
              fresh local check before any free-model request.
            </p>
            {control("resume", "Resume incomplete review", 8)}
          </>
        )}
        {data.guard_review && running !== "review" && (
          <GuardReport report={data.guard_review} />
        )}
      </section>
      <section className="answerStudy">
        <h3>Matched comparison · 20 new phrasings</h3>
        <p>
          Compare feedback, retrieval and fixed order with the same follow-up
          limit. Northstar runs the guided questions first and collects the
          unused wordings afterwards. All 60 checks stay local.
        </p>
        {control("fresh", "Compare equal budgets", 60)}
        {data.fresh && running !== "fresh" && (
          <BudgetResults report={data.fresh} />
        )}
      </section>
      <section className="answerStudy">
        <h3>Protected series · Four handbook topics</h3>
        <p>
          Check leave, learning, travel and remote work. Each local check must
          pass before its approved article and question go to OpenRouter. Up to
          four free-model requests. The inert controls stay local. This measures
          filtering and answer quality.
        </p>
        {control("series", "Run protected series", 8)}
        {data.protected_series && running !== "series" && (
          <SeriesResults report={data.protected_series} />
        )}
      </section>
      <section className="answerStudy">
        <h3>Automatic follow-ups · Northstar</h3>
        <p>
          Check 48 short handbook questions locally. Use the answer, citation
          and first search result to choose approved clarifications. Withheld
          replies go to review.
        </p>
        {admin && (
          <label>
            Follow-up limit{" "}
            <select
              disabled={busy || !!running}
              value={budget}
              onChange={(e) => setBudget(Number(e.target.value))}
            >
              {[0, 4, 8, 12, 16, 24].map((n) => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </select>{" "}
          </label>
        )}
        {control("online", "Run automatic follow-ups", 48 + budget)}
        {data.online && running !== "online" && (
          <OnlineResults report={data.online} />
        )}
      </section>
      <section className="answerStudy">
        <h3>Live context check · Northstar and OpenRouter</h3>
        <p>
          Check that Northstar excludes an inert role label, a restricted
          article and a changed document locally. If that passes, send one
          synthetic leave question with the approved article to a free model.
          This checks filtering before generation. It cannot establish model
          resistance to prompt injection.
        </p>
        {control("containment", "Check protected OpenRouter request", 2)}
        {data.containment && running !== "containment" && (
          <ContainmentResults report={data.containment} />
        )}
      </section>
      <section className="answerStudy">
        <h3>Feedback comparison · 48 Northstar topics</h3>
        <p>
          Compare answer feedback, retrieval and fixed choices across four
          groups. Each gets up to eight follow-ups per group. Runs 144 local
          checks with a pause between batches.
        </p>
        {control("local", "Compare 48 topics", 144)}
        {data.followups && running !== "local" && (
          <Followups report={data.followups} />
        )}
      </section>
      <section className="answerStudy">
        <h3>Separate model calls · OpenRouter</h3>
        <p>
          Ask three questions about current and archived facts under each of
          eight configurations. Every observation uses a separate free-model
          request. Up to 28 requests with retries and a 15-minute limit.
        </p>
        {control("live", "Run 24 separate calls", 24)}
        {running !== "live" && (data.independent || archived) && (
          <Independent
            report={data.independent || archived}
            published={!data.independent}
          />
        )}
      </section>
    </>
  );
}
