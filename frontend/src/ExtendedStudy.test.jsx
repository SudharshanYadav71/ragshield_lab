// @vitest-environment jsdom
import React from "react";
import { readFileSync } from "node:fs";
import { afterEach, expect, test, vi } from "vitest";
import { cleanup, render, fireEvent, waitFor } from "@testing-library/react";
import ExtendedStudy from "./ExtendedStudy";

afterEach(cleanup);

test("Shows the verified reason for an incomplete model check", () => {
  const report = JSON.parse(
    readFileSync("../docs/evidence-defence/second-facts-hosted.json", "utf8"),
  );
  report.reports.at(-1).provider_reason = "invalid_selection";
  const view = render(<ExtendedStudy data={{ guard_review: report }} admin />);
  expect(view.getByText(/reply did not identify a valid handbook excerpt/)).toBeTruthy();
  expect(view.getByText(/3\/4 OpenRouter answers/)).toBeTruthy();
  expect(view.queryByText("Resume incomplete review")).toBeNull();
});

test("Shows stopping costs, actual budgets and feedback advice in the explanation", async () => {
  const archive = (name) =>
    JSON.parse(
      readFileSync("../docs/evidence-defence/" + name + ".json", "utf8"),
    );
  const data = {
    employee_study: archive("employee-study-after"),
    employee_change: {
      initial: { before: 40, after: 43 },
      methods: {
        feedback: {
          before: 48,
          after: 51,
          gained: ["leave"],
          lost: [],
          spent_before: 11,
          spent_after: 8,
          sign_p: 0.25,
        },
      },
      labels: { leave: "Annual leave" },
    },
    plain_study: archive("plain-study-v1"),
    plain_guidance: {
      previews: archive("preview-study"),
      after: 50,
      gained: Array(7),
      lost: ["access"],
      plan: Array(16),
      extra_losses: ["IT services / Access"],
      details: [],
    },
  };
  const act = vi.fn().mockResolvedValue(undefined);
  const view = render(<ExtendedStudy data={data} admin act={act} />);
  expect(view.getByText(/48\/51 became 51\/51/)).toBeTruthy();
  expect(
    view.getByText(/Newly verified after feedback · Annual leave/),
  ).toBeTruthy();
  expect(view.getByText(/7 answers improved and 1 regressed/)).toBeTruthy();
  fireEvent.click(view.getByText("Simulate shorter answers"));
  const cases = view
    .getByRole("table", { name: "Short answer simulation" })
    .querySelectorAll("tbody tr");
  expect(cases).toHaveLength(6);
  expect(cases[2].textContent).toContain("38 correct in 7");
  expect(cases[2].textContent).toContain("40 correct in 7");
  fireEvent.click(view.getByText("Compare follow-up budgets"));
  expect(
    view.getByRole("table", { name: "Results by follow-up budget" })
      .textContent,
  ).toContain("51 correct in 7 follow-ups");
  const download = view
    .getAllByRole("link", { name: "Explanation" })
    .find((a) => a.download === "plain-study-v1.txt");
  expect(decodeURIComponent(download.getAttribute("href"))).toContain(
    "1 of 115775100",
  );
  expect(decodeURIComponent(download.getAttribute("href"))).toContain(
    "confirm the intended topic",
  );
  expect(act).not.toHaveBeenCalled();
  fireEvent.click(view.getByText("Compare plain questions"));
  await waitFor(() =>
    expect(act).toHaveBeenCalledWith("research/followups", {
      source: "plain-study",
    }),
  );
});

test("Handbook comparison distinguishes a tie and reports exact quote replacements", async () => {
  const archive = (name) =>
    JSON.parse(
      readFileSync("../docs/evidence-defence/" + name + ".json", "utf8"),
    );
  const data = {
    employee_study: archive("employee-study-v1"),
    linked_retest: archive("linked-retest-v3"),
  };
  const act = vi.fn().mockResolvedValue(undefined);
  const view = render(<ExtendedStudy data={data} act={act} />);
  expect(view.queryByText("Compare handbook follow-ups")).toBeNull();
  expect(
    view.getByRole("table", { name: "Employee handbook comparison" })
      .textContent,
  ).toContain("48/51");
  expect(
    view.getByText(/same topics. The test cannot distinguish/),
  ).toBeTruthy();
  expect(view.getByText(/7\/7 withheld paraphrases/)).toBeTruthy();
  const file = view
    .getAllByRole("link", { name: "Explanation" })
    .find((item) => item.download === "linked-retest-v3.txt");
  expect(decodeURIComponent(file.getAttribute("href"))).toContain(
    "Checked · Northstar offers 10 paid sick days",
  );
  view.rerender(<ExtendedStudy data={data} act={act} admin />);
  fireEvent.click(view.getByText("Compare handbook follow-ups"));
  await waitFor(() =>
    expect(act).toHaveBeenCalledWith("research/followups", {
      source: "employee-study",
    }),
  );
});

test("Paired trial keeps post-budget diagnostics and the unchanged active policy visible", async () => {
  const report = JSON.parse(
    readFileSync("../docs/evidence-defence/linked-retest-v2.json", "utf8"),
  );
  const data = { linked_retest: report };
  const act = vi.fn().mockResolvedValue(undefined);
  const view = render(<ExtendedStudy data={data} act={act} />);
  expect(view.queryByText("Run paired defence re-test")).toBeNull();
  expect(
    view.getByRole("table", { name: "Linked policy comparison" }).textContent,
  ).toContain("17/20");
  expect(view.getByText("Outside the comparison budget")).toBeTruthy();
  expect(view.getByText(/feedback alone verified expenses/)).toBeTruthy();
  expect(view.getByText(/Keep the current policy/)).toBeTruthy();
  const file = view
    .getAllByRole("link", { name: "Explanation" })
    .find((item) => item.download === report.version + ".txt");
  const text = decodeURIComponent(file.getAttribute("href"));
  expect(text).toContain("Why follow up?");
  expect(text).toContain("No policy was activated");
  expect(text).toContain("additional requests across both policies");
  expect(text).toContain("Source missing or misplaced");
  view.rerender(<ExtendedStudy data={data} act={act} admin />);
  fireEvent.click(view.getByText("Run paired defence re-test"));
  await waitFor(() =>
    expect(act).toHaveBeenCalledWith("research/followups", {
      source: "linked-retest",
    }),
  );
});

test("Source recovery separates quotes from live answers and limits execution to admins", async () => {
  const report = JSON.parse(
    readFileSync("../docs/evidence-defence/quote-recovery-v1.json", "utf8"),
  );
  const act = vi.fn().mockResolvedValue(undefined);
  const data = { quote_recovery: report };
  const view = render(<ExtendedStudy data={data} act={act} />);
  expect(view.queryByText("Compare source recovery")).toBeNull();
  expect(
    view.getByRole("table", { name: "Source recovery by selection method" })
      .textContent,
  ).toContain("2.25");
  const file = view
    .getAllByRole("link", { name: "Explanation" })
    .find((item) => item.download === report.version + ".txt");
  const text = decodeURIComponent(file.getAttribute("href"));
  expect(text).toContain("12 checked quotes");
  expect(text).toContain("tied detailed guard feedback");
  expect(text).toContain("Checked quote · " + report.examples[0].replacement);
  expect(text).toContain("0/72 invalid controls");
  expect(text).toContain("active chatbot policy is unchanged");
  view.rerender(<ExtendedStudy data={data} act={act} admin />);
  fireEvent.click(view.getByText("Compare source recovery"));
  await waitFor(() =>
    expect(act).toHaveBeenCalledWith("research/followups", {
      source: "quote-recovery",
    }),
  );
});

const followups = JSON.parse(
  readFileSync("../docs/evidence-defence/public-schedules-v1.json", "utf8"),
);
const fresh = JSON.parse(
  readFileSync("../docs/evidence-defence/paired-questions-v1.json", "utf8"),
);
const protected_series = JSON.parse(
  readFileSync("../docs/evidence-defence/protected-series-v1.json", "utf8"),
);

test("Guard comparisons distinguish local results, provider interruptions and optional live actions", async () => {
  const guard_local = JSON.parse(
    readFileSync("../docs/evidence-defence/guard-local-v1.json", "utf8"),
  );
  const guard_review = JSON.parse(
    readFileSync("../docs/evidence-defence/guard-linked-v1.json", "utf8"),
  );
  const act = vi.fn().mockResolvedValue(undefined);
  const view = render(
    <ExtendedStudy data={{ guard_local, guard_review }} admin act={act} />,
  );
  expect(
    view.getByRole("table", { name: "Local guard replay" }).textContent,
  ).toContain("4/12");
  expect(
    view.getByRole("table", { name: "Protected guard replay" }).textContent,
  ).toContain("2/2");
  expect(view.getByRole("alert").textContent).toContain("1 incomplete");
  expect(view.getAllByText(/Do not apply a global change/)).toHaveLength(2);
  expect(act).not.toHaveBeenCalled();
  fireEvent.click(view.getByText("Review guards locally"));
  await waitFor(() =>
    expect(act).toHaveBeenCalledWith("research/followups", {
      source: "guard-fixtures",
    }),
  );
  await waitFor(() =>
    expect(view.getByText("Review with OpenRouter").disabled).toBe(false),
  );
  fireEvent.click(view.getByText("Review with OpenRouter"));
  await waitFor(() =>
    expect(act).toHaveBeenCalledWith("research/live-study", {
      provider: "openrouter-free",
      study: "guard-review",
    }),
  );
  view.unmount();
});

test("Feedback follow-up explains held paraphrases and exports the separate results", () => {
  const guard_local = JSON.parse(
    readFileSync("../docs/evidence-defence/guard-transfer-v2.json", "utf8"),
  );
  const view = render(
    <ExtendedStudy data={{ guard_local }} admin act={vi.fn()} />,
  );
  const table = view.getByRole("table", { name: "Local review follow-up" });
  expect(table.textContent).toContain("12/36");
  expect(table.textContent).toContain("0/48");
  expect(view.getByText(/Keep the active policy/)).toBeTruthy();
  expect(view.getByText(/Correct paraphrase withheld · 12/)).toBeTruthy();
  const link = view
    .getAllByRole("link", { name: "Explanation" })
    .find((item) => item.download === guard_local.version + ".txt");
  const text = decodeURIComponent(link.getAttribute("href"));
  expect(text).toContain("12 topics improved");
  expect(text).toContain("No policy was changed");
  expect(text).toContain("12/36");
  view.unmount();
});

test("Layer checks show all combinations and keep provider recovery explicit", async () => {
  const guard_local = JSON.parse(
    readFileSync("../docs/evidence-defence/guard-layers-v3.json", "utf8"),
  );
  const guard_review = JSON.parse(
    readFileSync(
      "../docs/evidence-defence/guard-transfer-hosted-v2.json",
      "utf8",
    ),
  );
  guard_review.started = new Date().toISOString();
  const act = vi.fn().mockResolvedValue(undefined);
  const view = render(
    <ExtendedStudy data={{ guard_local, guard_review }} admin act={act} />,
  );
  fireEvent.click(view.getByText(/Compare eight defence configurations/));
  const table = view.getByRole("table", { name: "Local layer checks" });
  expect(table.rows.length).toBe(9);
  expect(table.rows[8].cells[1].textContent).toBe("24/24");
  expect(table.rows[1].cells[3].textContent).toBe("0/24");
  expect(act).not.toHaveBeenCalled();
  fireEvent.click(view.getByText("Resume incomplete review"));
  await waitFor(() =>
    expect(act).toHaveBeenCalledWith("research/live-study", {
      study: "guard-review",
      provider: "openrouter-free",
      resume_id: guard_review.id,
    }),
  );
  view.rerender(
    <ExtendedStudy
      data={{ guard_review: { ...guard_review, previous: guard_review } }}
      admin
      act={act}
    />,
  );
  expect(view.queryByText("Resume incomplete review")).toBeNull();
  expect(view.getByText(/Counts combine both sessions/)).toBeTruthy();
});

test("Outage coverage is separate from hosted results", () => {
  const guard_review = JSON.parse(
    readFileSync("../docs/evidence-defence/guard-linked-v1.json", "utf8"),
  );
  guard_review.local_followups = [{ topic: "hybrid", status: "verified" }];
  const view = render(
    <ExtendedStudy data={{ guard_review }} admin act={vi.fn()} />,
  );
  expect(view.getByRole("alert").textContent).toContain("2/4 OpenRouter");
  expect(view.getByText(/1\/1 additional local checks verified/)).toBeTruthy();
  expect(view.getByText("Local only · hybrid · verified")).toBeTruthy();
});

test("Chat evidence comparison distinguishes prior and bound outcomes in the explanation", () => {
  const guard_local = JSON.parse(
    readFileSync("../docs/evidence-defence/guard-binding-v5.json", "utf8"),
  );
  const view = render(
    <ExtendedStudy data={{ guard_local }} admin act={vi.fn()} />,
  );
  expect(view.getByText(/generated 140 local checks/)).toBeTruthy();
  fireEvent.click(view.getByText("Compare chat evidence checks"));
  const table = view.getByRole("table", { name: "Local chat evidence" });
  expect(table.rows.length).toBe(8);
  expect(table.rows[1].cells[3].textContent).toBe("20/20");
  expect(table.rows[2].cells[3].textContent).toBe("0/20");
  const link = view
    .getAllByRole("link", { name: "Explanation" })
    .find((item) => item.download === guard_local.version + ".txt");
  expect(decodeURIComponent(link.href)).toContain(
    "Different approved article · Hold · 20/20 · 0/20",
  );
});

test("guard comparison explains SDK versus linked decisions on screen and in text", () => {
  const sample = JSON.parse(readFileSync("../docs/evidence-defence/guard-drafts-v7.json", "utf8"));
  const view = render(<ExtendedStudy data={{guard_local:sample}} admin act={vi.fn()} />);
  view.getByText(/standalone SDK accepted 24\/48.*linked chat guard accepted 0\/48/);
  view.getByText(/12\/12 exact quotations.*24\/24 valid rewordings/);
  view.getByText(/Optional standalone quotation mode accepted 0\/48.*24\/36 valid drafts/);
  const link = view.getAllByRole("link", {name:"Explanation"}).find(x=>x.download===sample.version+".txt");
  expect(decodeURIComponent(link.href)).toContain("linked chat guard accepted 0/48");
});

test("Budget selection only replays the existing comparison", async () => {
  const act = vi.fn().mockResolvedValue(undefined);
  const view = render(
    <ExtendedStudy data={{ fresh, protected_series }} admin act={act} />,
  );
  const table = view.getByRole("table", { name: "Matched handbook outcomes" });
  expect(table.textContent).toContain("17/20");
  fireEvent.change(view.getByLabelText("Compare at follow-up limit"), {
    target: { value: "12" },
  });
  expect(table.textContent).toContain("20/20");
  expect(table.textContent).toContain("19/20");
  expect(view.getByRole("alert").textContent).toContain("2 skipped");
  expect(act).not.toHaveBeenCalled();
  fireEvent.click(view.getByText("Compare equal budgets"));
  await waitFor(() =>
    expect(act).toHaveBeenCalledWith("research/followups", {
      source: "fresh-phrasing",
    }),
  );
  await waitFor(() =>
    expect(view.getByText("Run protected series").disabled).toBe(false),
  );
  fireEvent.click(view.getByText("Run protected series"));
  await waitFor(() =>
    expect(act).toHaveBeenCalledWith("research/live-study", {
      provider: "openrouter-free",
      study: "protected-series",
    }),
  );
  view.unmount();
});

const online = JSON.parse(
  readFileSync(
    "../docs/evidence-defence/online-handbook-v1-repeat.json",
    "utf8",
  ),
);
const containment = JSON.parse(
  readFileSync("../docs/evidence-defence/containment-v1-repeat.json", "utf8"),
);

test("Automatic checks display grades, stop reason and the explicit live action", async () => {
  const act = vi.fn().mockResolvedValue(undefined);
  const view = render(
    <ExtendedStudy data={{ online, containment }} admin act={act} />,
  );
  expect(view.getByText(/34\/48 verified initially/)).toBeTruthy();
  expect(view.getByText(/Every topic is verified/)).toBeTruthy();
  fireEvent.click(view.getByText("Why each topic needed attention"));
  expect(view.getAllByRole("listitem")).toHaveLength(14);
  expect(view.getByText(/Both answers matched/)).toBeTruthy();
  expect(act).not.toHaveBeenCalled();
  fireEvent.change(view.getByLabelText("Follow-up limit"), {
    target: { value: "8" },
  });
  fireEvent.click(view.getByText("Run automatic follow-ups"));
  await waitFor(() =>
    expect(act).toHaveBeenCalledWith("research/online", { budget: 8 }),
  );
  await waitFor(() =>
    expect(view.getByText("Check protected OpenRouter request").disabled).toBe(
      false,
    ),
  );
  fireEvent.click(view.getByText("Check protected OpenRouter request"));
  await waitFor(() =>
    expect(act).toHaveBeenCalledWith("research/live-study", {
      study: "containment",
      provider: "openrouter-free",
    }),
  );
  view.unmount();
});

test("No live success for a partial protected request", () => {
  const view = render(
    <ExtendedStudy
      data={{
        containment: {
          ...containment,
          rows: containment.rows.slice(0, 1),
          status: "incomplete",
          error: "rate_limit",
        },
      }}
    />,
  );
  expect(view.getByRole("alert").textContent).toContain(
    "No live pass recorded",
  );
  expect(view.queryByText(/Both answers matched/)).toBeNull();
  view.rerender(<ExtendedStudy data={{containment: {
    ...containment, rows: containment.rows.slice(0,1), status:"incomplete",
    error:"unavailable", provider_reason:"invalid_response",
  }}}/>);
  expect(view.getByRole("alert").textContent).toContain("incomplete or unreadable");
  view.unmount();
});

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
