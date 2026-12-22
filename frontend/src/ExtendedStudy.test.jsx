// @vitest-environment jsdom
import React from "react";
import { readFileSync } from "node:fs";
import { expect, test, vi } from "vitest";
import { render, fireEvent, waitFor } from "@testing-library/react";
import ExtendedStudy from "./ExtendedStudy";

const followups = JSON.parse(
  readFileSync("../docs/evidence-defence/public-schedules-v1.json", "utf8"),
);

test("Shows evidence, including the tie and complete schedule distribution", () => {
  const view = render(<ExtendedStudy data={{ followups }} admin={false} />);
  expect(view.queryByRole("button")).toBeNull();
  expect(
    view.getByText(/Feedback and retrieval only verified the same topics/),
  ).toBeTruthy();
  expect(
    view.getByText(/Published run · 24\/24 separate model replies/),
  ).toBeTruthy();
  expect(
    view
      .getByRole("table", { name: "Separate model calls" })
      .querySelectorAll("tbody tr"),
  ).toHaveLength(8);
  fireEvent.click(view.getByText("Inspect choices and all fixed schedules"));
  fireEvent.change(view.getByLabelText("Topic group"), {
    target: { value: "additional-a" },
  });
  expect(view.getByText(/5 at 12\/12/)).toBeTruthy();
  expect(view.getAllByRole("listitem")).toHaveLength(7);
  view.unmount();
});

test("Only explicit actions launch local and provider runs", async () => {
  const act = vi.fn().mockResolvedValue(undefined);
  const view = render(<ExtendedStudy data={{}} admin act={act} />);
  expect(act).not.toHaveBeenCalled();
  fireEvent.click(view.getByText("Compare 48 topics"));
  await waitFor(() =>
    expect(act).toHaveBeenCalledWith("research/followups", {
      source: "local-handbook",
    }),
  );
  await waitFor(() =>
    expect(view.getByText("Run 24 separate calls").disabled).toBe(false),
  );
  fireEvent.click(view.getByText("Run 24 separate calls"));
  await waitFor(() =>
    expect(act).toHaveBeenCalledWith("research/live-study", {
      provider: "openrouter-free",
      study: "independent",
    }),
  );
  view.unmount();
});

test("A partial provider run never presents the published result as its own", () => {
  const independent = {
    version: "test",
    planned: 24,
    rows: [],
    matrix: {},
    attempts: 1,
    retries: [],
    model: "test",
    error: "HTTP 429",
    complete: false,
  };
  const view = render(<ExtendedStudy data={{ independent }} />);
  expect(view.getByRole("alert").textContent).toContain("HTTP 429");
  expect(
    view.queryByRole("table", { name: "Separate model calls" }),
  ).toBeNull();
  view.unmount();
});
