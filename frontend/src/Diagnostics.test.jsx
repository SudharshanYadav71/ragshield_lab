// @vitest-environment jsdom
import React from "react";
import { readFileSync } from "node:fs";
import { expect, test } from "vitest";
import { fireEvent, render } from "@testing-library/react";
import Diagnostics from "./Diagnostics";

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
