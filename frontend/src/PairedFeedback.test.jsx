// @vitest-environment jsdom
import React from "react";
import { readFileSync } from "node:fs";
import { test, expect } from "vitest";
import { render, fireEvent } from "@testing-library/react";
import PairedFeedback, { pairedText } from "./PairedFeedback";

test("Paired results expose both directions of disagreement and the frozen replay", () => {
  const study = JSON.parse(
    readFileSync("../docs/evidence-defence/paired-held-out.json", "utf8"),
  );
  const v = render(<PairedFeedback study={study} />);
  expect(
    v.getByText(/Fixed order found 7 that this method missed/),
  ).toBeTruthy();
  fireEvent.change(v.getByRole("combobox"), { target: { value: "once" } });
  expect(v.getByText(/Direct feedback found 8 sources/)).toBeTruthy();
  fireEvent.click(v.getByText("Trace a stepwise clarification"));
  expect(v.getAllByRole("listitem")).toHaveLength(3);
  fireEvent.click(v.getByText(/Compare the same stepwise/));
  expect(v.getAllByRole("row")).toHaveLength(9);
  expect(
    decodeURIComponent(v.getByRole("link").href).split("\r\n"),
  ).toHaveLength(17);
  expect(pairedText(study).join("\n")).toContain("54 to 0");
  v.unmount();
});
