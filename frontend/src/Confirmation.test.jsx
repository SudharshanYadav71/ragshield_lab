// @vitest-environment jsdom
import React from "react";
import { readFileSync } from "node:fs";
import { expect, test } from "vitest";
import { render, fireEvent } from "@testing-library/react";
import Confirmation from "./Confirmation";

test("Reply comparisons and visible explanations use the current run", () => {
  const { summary } = JSON.parse(
    readFileSync("../docs/evidence-confirmation/held-out.json", "utf8"),
  );
  const view = render(<Confirmation study={summary} />);
  expect(view.getByText("10.4 / 16")).toBeTruthy();
  expect(view.getByText(/from 2 to 0/)).toBeTruthy();
  fireEvent.click(view.getByText(/Review 8 clarification/));
  expect(view.getAllByRole("listitem")).toHaveLength(8);
  expect(view.container.textContent).toContain(summary.examples[0].next);
  summary.methods.qualified.solved = 9;
  summary.contrasts.fixed.delta = -1;
  view.rerender(<Confirmation study={summary} />);
  expect(view.container.textContent).not.toContain("worked best");
  expect(view.getByText(/averaged -1.0/)).toBeTruthy();
  view.unmount();
});
