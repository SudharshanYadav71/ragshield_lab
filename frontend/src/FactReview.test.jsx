// @vitest-environment jsdom
import React from "react";
import { readFileSync } from "node:fs";
import { afterEach, expect, test, vi } from "vitest";
import { cleanup, render, fireEvent, waitFor } from "@testing-library/react";
import ExtendedStudy from "./ExtendedStudy";

afterEach(cleanup);
const report = JSON.parse(
  readFileSync("../docs/evidence-defence/second-facts-v1.json", "utf8"),
);
const review = {
  id: report.id,
  checked: 13,
  answered: 50,
  intercepted: [],
  deferred: ["deploy"],
  missed: ["learning"],
  remaining: ["learning"],
  median_ms: 120,
  repeat: { changed: [], same_plans: true },
  details: [
    {
      topic: "learning",
      question: "Where should I send proof of payment for a course?",
      title: "People / Learning budget",
      fact: "submit your receipt through Expenses",
      grade: "wrong_source",
      decision: "unchanged",
      source: "Required training",
      selected: true,
      next_grade: "wrong_source",
      clarification: "Which system takes my receipt after a training purchase?",
      next_source: "Purchase orders",
    },
  ],
};

test("Equal-cost study exposes misses, verified evidence and repeatability", async () => {
  const act = vi.fn().mockResolvedValue(undefined);
  const data = { second_facts: report, fact_review: review };
  const view = render(<ExtendedStudy data={data} act={act} />);
  expect(view.queryByText("Check new handbook facts")).toBeNull();
  expect(view.getByText(/Both primary methods used 5/)).toBeTruthy();
  expect(view.getByText(/Two runs matched/)).toBeTruthy();
  fireEvent.click(view.getByText("Methods and actual request counts"));
  const table = view.getByRole("table", { name: "Fresh fact comparison" });
  expect(table.textContent).toContain("50/51");
  expect(table.textContent).toContain("49/51");
  fireEvent.click(view.getByText("Inspect feedback and review decisions"));
  const selector = view.getByLabelText(/Show topics/);
  fireEvent.change(selector, { target: { value: "intercepted" } });
  expect(view.getByText("No topics in this group.")).toBeTruthy();
  fireEvent.change(selector, { target: { value: "remaining" } });
  fireEvent.click(view.getByText(review.details[0].question));
  expect(view.getByText(/Feedback did not resolve this topic/)).toBeTruthy();
  const file = view
    .getAllByRole("link", { name: "Explanation" })
    .find((link) => link.download === report.version + ".txt");
  expect(decodeURIComponent(file.getAttribute("href"))).toContain(
    "Learning budget",
  );
  expect(act).not.toHaveBeenCalled();
  view.rerender(<ExtendedStudy data={data} act={act} admin />);
  fireEvent.click(view.getByText("Check new handbook facts"));
  await waitFor(() =>
    expect(act).toHaveBeenCalledWith("research/followups", {
      source: "second-facts",
    }),
  );
});

test("Hides grades when evidence and feedback do not match", () => {
  const view = render(
    <ExtendedStudy
      data={{ second_facts: report, fact_review: { ...review, id: "other" } }}
    />,
  );
  expect(view.getByRole("alert").textContent).toContain(
    "could not be verified",
  );
  expect(view.queryByText(/Both primary methods/)).toBeNull();
});

test("The pre-repair study remains available after a different build is tested", () => {
  const data = {
    second_facts: { ...report, id: "updated", revision: "newer" },
    fact_review: { ...review, id: "updated", repeat: { unavailable: true } },
    fact_reference: { report, review },
  };
  const view = render(<ExtendedStudy data={data} />);
  expect(view.getByText(/regression check on known questions/)).toBeTruthy();
  fireEvent.change(view.getByLabelText("Evidence"), {
    target: { value: "primary" },
  });
  expect(view.getByText(/Published study/)).toBeTruthy();
  expect(view.getByText(/Two runs matched/)).toBeTruthy();
  expect(view.queryByText(/regression check on known questions/)).toBeNull();
});
