import React, { useState } from "react";
import { compatible, scanLabel } from "./evidence";

export default function Compare({ scans, busy, act }) {
  const [baseline, change] = useState("");
  const candidates = scans.filter((a) => scans.some((b) => compatible(a, b)));
  const before = candidates.find((s) => s.id === baseline) || candidates.at(-1);
  const options = before ? scans.filter((s) => compatible(before, s)) : [];
  if (!before)
    return (
      <p>
        Run two assessments with matching evidence source, target and model.
        Both need valid cases in common.
      </p>
    );
  const option = (s) => (
    <option key={s.id} value={s.id}>
      {scanLabel(s)}
    </option>
  );
  return (
    <>
      <p>
        Only matching sources, targets and models can be paired. Unmatched or
        inconclusive cases are excluded.
      </p>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          act(
            "experiments/compare?" +
              new URLSearchParams(new FormData(e.currentTarget)),
            {},
          );
        }}
      >
        <label>
          before
          <select
            name="before"
            value={before.id}
            onChange={(e) => change(e.target.value)}
          >
            {candidates.map(option)}
          </select>
        </label>
        <label>
          after
          <select name="after" key={before.id}>
            {options.map(option)}
          </select>
        </label>
        <button disabled={busy}>Compare</button>
      </form>
    </>
  );
}
