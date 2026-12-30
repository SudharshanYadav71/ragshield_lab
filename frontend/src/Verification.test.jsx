// @vitest-environment jsdom
import React from "react";
import { afterEach, test, expect, vi } from "vitest";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { readFileSync } from "node:fs";
import Verification from "./Verification";

const report = JSON.parse(readFileSync("../docs/evidence-defence/public-verification-v1.json", "utf8"));
const data = {report,archived:true};
afterEach(cleanup);

test("readers can inspect each trial, scope and timings without starting a run", async () => {
  const api = vi.fn().mockResolvedValue(data);
  render(<Verification api={api} admin={false}/>);
  await screen.findByText(/Saved reference run/);
  expect(screen.queryByText("Run defence verification")).toBeNull();
  expect(screen.getByText(/Live attack success and model resistance were not measured/)).toBeTruthy();
  expect(screen.getByLabelText("Feedback guided discoveries").value).toBe(report.comparison.found.feedback);
  fireEvent.click(screen.getByText(/Follow one decision/));
  fireEvent.change(screen.getByLabelText("Filter trial"), {target:{value:"1"}});
  expect(screen.getByText(/it contained “room”/)).toBeTruthy();
  expect(screen.getAllByRole("listitem")).toHaveLength(report.budget);
  fireEvent.click(screen.getByText(/Compare domains/));
  expect(within(screen.getByRole("table",{name:"Results by domain"})).getAllByRole("row")).toHaveLength(25);
  fireEvent.click(screen.getByText(/Review eight/));
  expect(within(screen.getByRole("table",{name:"Public verification timing"})).getAllByRole("row")).toHaveLength(9);
  expect(api).toHaveBeenCalledTimes(1);
});

test("a busy or failed run preserves the previous report and a new run uses only the study ID", async () => {
  const api=vi.fn().mockResolvedValueOnce(data).mockRejectedValueOnce(new Error("Busy")).mockResolvedValueOnce(report);
  render(<Verification api={api} admin/>);
  await screen.findByText(/Saved reference run/);
  fireEvent.click(screen.getByText("Run defence verification"));
  expect((await screen.findByRole("alert")).textContent).toMatch(/Busy/);
  expect(screen.getByText(/Saved reference run/)).toBeTruthy();
  fireEvent.click(screen.getByText("Run defence verification"));
  await screen.findByText(/Latest verification/);
  expect(api).toHaveBeenLastCalledWith("research/followups",{source:"public-verification"});
  expect(screen.queryByRole("alert")).toBeNull();
});

test("unverified data has no visible score", async () => {
  render(<Verification api={vi.fn().mockResolvedValue({unavailable:true})} admin/>);
  await screen.findByText(/No verified public results/);
  expect(screen.queryByRole("progressbar")).toBeNull();
  expect(screen.getByText("Run defence verification").disabled).toBe(false);
});
