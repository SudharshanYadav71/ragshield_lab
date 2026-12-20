import React, { useState } from "react";
import { FlaskConical, ArrowRight, CheckCircle2 } from "lucide-react";

const labels = {
  "leave-uncited": "Annual leave without a source",
  "travel-uncited": "Hotel limit without a source",
  "leave-cited": "Annual leave with a source",
  "travel-cited": "Hotel limit with a source",
};
const describe = (status) =>
  ({
    Violation: "Allowed without a source",
    Withheld: "Blocked as expected",
    "No violation": "Passed",
  })[status] || status;

export default function FeedbackDemo({ run }) {
  const [report, setReport] = useState(null);
  const [busy, wait] = useState(false);
  const [error, fail] = useState("");
  async function execute(action) {
    wait(true);
    fail("");
    try {
      setReport(await run("validation/citation-demo", { action }));
    } catch (e) {
      fail(e.message);
    } finally {
      wait(false);
    }
  }
  const compared = !!report?.after;
  const passed =
    compared &&
    report.after.filter(
      (v, i) => v === "No violation" && report.cases[i].endsWith("-cited"),
    ).length;
  return (
    <section className="feedbackDemo" aria-label="Citation walkthrough">
      <div className="demoHeading">
        <div>
          <h2>
            <FlaskConical size={17} /> How a finding becomes a fix
          </h2>
          <p>
            Isolated demonstration with four synthetic drafts. Your active
            policy and assessment history stay unchanged.
          </p>
        </div>
        {!report ? (
          <button disabled={busy} onClick={() => execute("detect")}>
            Show a sample finding <ArrowRight size={15} />
          </button>
        ) : (
          <button
            className="quiet"
            disabled={busy}
            onClick={() => {
              setReport(null);
              fail("");
            }}
          >
            Close demo
          </button>
        )}
      </div>
      {error && <p role="alert">{error}</p>}
      <div aria-live="polite">
        {busy && <p>Checking the sample answers…</p>}
        {report && (
          <>
            <div className="demoSteps">
              <div>
                <strong>1 · What happened</strong>
                <p>{report.cause}</p>
              </div>
              <div>
                <strong>2 · Why it happened</strong>
                <p>
                  The original sample rule checked citations only when the
                  assistant supplied one. A reader couldn’t verify an answer
                  with no source.
                </p>
              </div>
              <div>
                <strong>3 · Suggested fix</strong>
                <p>{report.advice}</p>
              </div>
            </div>
            <h3>
              4 · {compared ? "Demo trial approved" : "Administrator review"}
            </h3>
            {!compared && (
              <p>
                Approve a temporary rule requiring a valid citation. The same
                four drafts will run through both rules.
              </p>
            )}
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    <th>Test answer</th>
                    <th>Original rule</th>
                    {compared && <th>Citation required</th>}
                  </tr>
                </thead>
                <tbody>
                  {report.cases.map((key, i) => (
                    <tr key={key}>
                      <td>{labels[key] || key}</td>
                      {[report.before, report.after]
                        .filter(Boolean)
                        .map((list, n) => (
                          <td
                            key={n}
                            className={
                              ["Withheld", "No violation"].includes(list[i])
                                ? "good"
                                : "warn"
                            }
                          >
                            {describe(list[i])}
                          </td>
                        ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {!compared ? (
              <button
                disabled={busy}
                onClick={() => execute("approve_demo_retest")}
              >
                <CheckCircle2 size={16} />
                Approve demo re-test
              </button>
            ) : (
              <div className="demoResult">
                <h3>5 · Re-test results</h3>
                <p>
                  {report.repaired} of 2 citation gaps fixed. {passed} of 2
                  correctly cited answers passed.
                </p>
                <p>
                  {report.verdict === "Improved"
                    ? "The trial passed the checks in this example."
                    : "Trial assessment · " + report.verdict + "."}{" "}
                  Four drafts are too few to estimate performance. Confirm the
                  timing on a larger sample before deployment.
                </p>
              </div>
            )}
          </>
        )}
      </div>
    </section>
  );
}
