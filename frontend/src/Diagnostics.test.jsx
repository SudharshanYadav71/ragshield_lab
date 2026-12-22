// @vitest-environment jsdom
import React from "react";
import { readFileSync } from "node:fs";
import { expect, test } from "vitest";
import { fireEvent, render } from "@testing-library/react";
import Diagnostics from "./Diagnostics";

test("The current contact replay is visible and included in downloaded feedback", () => {
  const { diagnostics, paired } = JSON.parse(
    readFileSync("../docs/evidence-defence/contacts-held-out.json", "utf8"),
  );
  const study = {
    ...diagnostics,
    split: "held-out",
    evidence: [],
    guide: { topics: [], passed: 40, failed: 0, skipped: 0, policy: "v2" },
  };
  const view = render(<Diagnostics study={study} replay={paired} />);
  expect(
    view.getByText(/False refusals fell from 2 to 0 across 64/),
  ).toBeTruthy();
  const feedback = decodeURIComponent(
    view.getByText("Download diagnostic feedback").href,
  );
  expect(feedback).toContain("SDK allowed 2 exact directory matches");
  view.unmount();
});

test("Follow-up explanations separate correct answers from refusals", () => {
  const report = JSON.parse(
    readFileSync("../docs/evidence-defence/diagnostics-held-out.json", "utf8"),
  );
  const view = render(<Diagnostics study={report} />);
  expect(view.getByText(/144 automatic follow-ups/)).toBeTruthy();
  expect(
    view.getByText(/recovered 34 correct answers, withheld 1/),
  ).toBeTruthy();
  const selector = view.getByLabelText("Trace a follow-up");
  const refused = [...selector.options].find((o) =>
    o.text.includes("benign refusal"),
  );
  fireEvent.change(selector, { target: { value: refused.value } });
  expect(view.getByText(/newly generated neutral reference/)).toBeTruthy();
  fireEvent.click(view.getByText(/Published guide · 40 passed/));
  expect(view.getAllByRole("row")).toHaveLength(9);
  const feedback = decodeURIComponent(
    view.getByText("Download diagnostic feedback").href,
  );
  expect(feedback).toContain("missing citation withheld");
  expect(feedback).not.toContain("ALDER-CHECK-");
  view.unmount();
});
