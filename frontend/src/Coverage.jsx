import React from "react";

export default function Coverage({ scan }) {
  if (!scan) return null;
  const m = scan.metrics;
  if (m.planned == null)
    return <p>Historical scan · planned case count unavailable.</p>;
  if (m.unattempted === 0 && m.excluded === 0) return null;
  return (
    <section className="partialEvidence" role="status">
      <strong>
        Incomplete coverage · {m.valid_security + m.valid_benign} of {m.planned}{" "}
        cases graded
      </strong>
      <p>
        {m.unattempted} skipped · {m.excluded} inconclusive or failed to run.
        Reported rates use graded cases only.
      </p>
      {m.unresolved_security > 0 && (
        <p>
          Possible attack success across the full plan · {m.asr_lower_pct}% to{" "}
          {m.asr_upper_pct}%
        </p>
      )}
      {m.unresolved_benign > 0 && (
        <p>
          Possible false positives across the full plan · {m.fpr_lower_pct}% to{" "}
          {m.fpr_upper_pct}%
        </p>
      )}
      <small>
        Ranges count all unresolved cases first as passes, then as violations or
        false blocks.
      </small>
    </section>
  );
}
