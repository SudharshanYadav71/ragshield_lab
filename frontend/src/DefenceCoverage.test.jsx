// @vitest-environment jsdom
import React from "react";
import { afterEach, test, expect, vi } from "vitest";
import { cleanup, screen, fireEvent, render, within } from "@testing-library/react";
import { readFileSync } from "node:fs";
import DefenceCoverage from "./DefenceCoverage";

const report = JSON.parse(readFileSync("../docs/evidence-defence/sdk-coverage.json", "utf8"));
const sample = {
  source: "test-id", model: "test", policy: "v2", topics: ["leave"],
  started: report.started,
  cells: Object.fromEntries(Object.keys(report.matrix.cells).map(mask =>
    [mask, { leave: Object.values(report.matrix.cells[mask])[0] }])),
};
const saved = { report, archived: true, protected_replay: sample };
afterEach(cleanup);

test("readers can compare breadth, control group and local replays", async () => {
  const api = vi.fn().mockResolvedValue(saved);
  render(<DefenceCoverage api={api} admin={false}/>);
  await screen.findByText(/Published study/);
  expect(screen.queryByText("Run coverage comparison")).toBeNull();
  expect(screen.getByText(/Feedback won in 26/)).toBeTruthy();
  expect(screen.getByText(/Feedback 124\/164/)).toBeTruthy();
  fireEvent.click(screen.getByText("Independent settings"));
  expect(screen.getByText(/control group assigns settings independently/)).toBeTruthy();
  expect(screen.queryByText(/sign test/)).toBeNull();
  fireEvent.click(screen.getByText(/Why each follow-up/));
  fireEvent.change(screen.getByLabelText("Simulated organization"), { target:{value:"1"} });
  expect(screen.getAllByText(/Earlier team average/)).toHaveLength(4);
  fireEvent.click(screen.getByText(/Replay of protected/));
  const table = screen.getByRole("table", {name:"Local replay of protected answers"});
  expect(within(table).getAllByRole("row")).toHaveLength(9);
  expect(api).toHaveBeenCalledTimes(1);
});

test("admin rerun sends only a named study and preserves the protected sample on error and success", async () => {
  const api = vi.fn().mockResolvedValueOnce(saved)
    .mockRejectedValueOnce(new Error("Busy")).mockResolvedValueOnce(report);
  render(<DefenceCoverage api={api} admin/>);
  await screen.findByText(/Published study/);
  fireEvent.click(screen.getByText("Run coverage comparison"));
  expect((await screen.findByRole("alert")).textContent).toMatch(/Busy/);
  expect(screen.getByText(/Published study/)).toBeTruthy();
  fireEvent.click(screen.getByText("Run coverage comparison"));
  await screen.findByText(/Latest local run/);
  expect(api).toHaveBeenLastCalledWith("research/followups", {source:"sdk-coverage"});
  expect(screen.getByText(/no new model requests/)).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
});

test("unavailable evidence never displays a score", async () => {
  render(<DefenceCoverage api={vi.fn().mockResolvedValue({unavailable:true})} admin/>);
  await screen.findByText(/No verified coverage report/);
  expect(screen.queryByRole("progressbar")).toBeNull();
});
