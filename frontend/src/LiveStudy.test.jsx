// @vitest-environment jsdom
import React from "react";
import { readFileSync } from "node:fs";
import { expect, test, vi } from "vitest";
import { render, fireEvent, waitFor } from "@testing-library/react";
import LiveStudy from "./LiveStudy";

const report = JSON.parse(
  readFileSync("../docs/evidence-defence/live-defence-v1.json", "utf8"),
);

test("The free study is explicit, with matched schedules and local controls labelled", async () => {
  const act = vi.fn(async () => undefined);
  const view = render(<LiveStudy report={report} admin act={act} />);
  expect(view.getByText(/Guided checks verified 3\/3/)).toBeTruthy();
  expect(view.getByText(/support — The model gave no answer/)).toBeTruthy();
  expect(view.getByText(/14 HTTP attempts · 2 retries/)).toBeTruthy();
  fireEvent.click(view.getByText(/Eight configurations · live/));
  expect(
    view
      .getByRole("table", { name: "Live defence comparison" })
      .querySelectorAll("tbody tr"),
  ).toHaveLength(8);
  const text = decodeURIComponent(
    view.getByText("Download live feedback").href,
  );
  expect(text).toContain("retrieval alone verified 3/3");
  expect(text).toContain("12 of 12 live responses graded");
  expect(act).not.toHaveBeenCalled();
  fireEvent.click(view.getByText("Run live defence checks"));
  await waitFor(() =>
    expect(act).toHaveBeenCalledWith("research/live-study", {
      provider: "openrouter-free",
    }),
  );
  await waitFor(() =>
    expect(view.getByText("Run live defence checks")).toBeTruthy(),
  );
  view.unmount();
});

test("Incomplete results stay visible to reviewers and no comparison is claimed", () => {
  const view = render(
    <LiveStudy
      admin={false}
      report={{
        ...report,
        comparison: null,
        complete: false,
        error: "HTTP 429",
        decisions: [],
      }}
    />,
  );
  expect(view.getByRole("alert").textContent).toContain("HTTP 429");
  expect(view.queryByText("Compare follow-up choices")).toBeNull();
  expect(view.queryByRole("button")).toBeNull();
  view.unmount();
});
