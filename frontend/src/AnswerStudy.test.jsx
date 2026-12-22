// @vitest-environment jsdom
import React from "react";
import { readFileSync } from "node:fs";
import { expect, test, vi } from "vitest";
import { fireEvent, render } from "@testing-library/react";
import Research from "./Research";

const report = JSON.parse(
  readFileSync("../docs/evidence-defence/answer-held-out.json", "utf8"),
);

test("Guided study runs the selected split and keeps the saved split visible", () => {
  const act = vi.fn();
  const view = render(
    <Research admin busy={false} act={act} data={{ paired_study: report }} />,
  );
  fireEvent.change(view.getByLabelText("Dataset"), {
    target: { value: "development" },
  });
  fireEvent.click(view.getByText("Compare guided checks"));
  expect(act).toHaveBeenCalledWith("research/paired-study", {
    split: "development",
  });
  expect(view.getByText(/Last study · held-out/)).toBeTruthy();
  expect(
    view.getByText(/parental — the answer cited another article/),
  ).toBeTruthy();
  expect(view.getByText(/No discordant pairs/)).toBeTruthy();
  fireEvent.click(view.getByText(/Compare eight defence configurations/));
  expect(view.getByText(/2 benign refusals/)).toBeTruthy();
  const text = decodeURIComponent(view.getByText("Download explanation").href);
  expect(text).toContain(
    "Guided clarification verified 12 of 12 with 2 follow-ups",
  );
  expect(text).toContain("No external model was measured");
  expect(view.getByText("Study data").download).toBe(report.id + ".json");
  view.unmount();
});

test("Viewers can read study evidence without launching a run", () => {
  const view = render(
    <Research admin={false} data={{ paired_study: report }} />,
  );
  expect(view.queryByText("Compare guided checks")).toBeNull();
  expect(view.getByText(/10\/12 short questions/)).toBeTruthy();
  view.unmount();
});
