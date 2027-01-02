// @vitest-environment jsdom
import { beforeAll, test, expect, vi } from "vitest";
import { configure, screen, fireEvent, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { readFileSync } from "node:fs";
const query = (role, name) =>
  within(document.querySelector("aside")).getByRole(role, { name });
const click = async (name) =>
  fireEvent.click(await screen.findByRole("button", { name }));
const view = async (name) => {
  fireEvent.click(query("link", name));
  await screen.findByRole("heading", { name, level: 1 });
};
const ready = async () =>
  waitFor(() => {
    expect(screen.queryByText("Processing…")).toBeNull();
    expect(screen.queryByRole("alert")).toBeNull();
  });
const sample = JSON.parse(readFileSync("../docs/replay.json", "utf8"));
const nativeFetch = globalThis.fetch;
beforeAll(async () => {
  // This file uses a real loopback server. Wait for state changes instead of
  // assuming each round trip and React render fit in jsdom's one-second default.
  configure({ asyncUtilTimeout: 5000 });
  document.body.innerHTML = '<div id="root"></div>';
  vi.stubGlobal("fetch", (path, params) =>
    nativeFetch(process.env.TEST_API + path, params),
  );
  vi.stubGlobal("confirm", () => true);
  await import("./main.jsx");
});
test("Sign in and reject a wrong token", async () => {
  const input = await screen.findByPlaceholderText("Workspace access token");
  fireEvent.change(input, { target: { value: "wrong" } });
  await click("Sign in");
  await screen.findByText("Unauthorized");
  fireEvent.change(input, { target: { value: "demo" } });
  await click("Sign in");
  await screen.findByText("Review queue", { selector: "h2" });
});
const navigation = ["Overview","Chatbot Integrations","Live Defence","Defence Policies",
  "Red-Team Scans","Plugins & Strategies","Findings","Defence Intelligence","Analytics & Metrics",
  "Experiments","Independent Results","Reports","Audit Logs","Settings","Research Validation"];
test.each(navigation)("Navigation link %s loads its own page", async (name) => {
  const links = within(document.querySelector("aside")).getAllByRole("link");
  expect(links.map(link=>link.getAttribute("aria-label"))).toEqual(navigation);
  await view(name);
  expect(screen.queryByRole("alert")).toBeNull();
});
test("Defence Intelligence opens the full handbook loop and keeps the simulated example separate", async () => {
  await view("Defence Intelligence");
  fireEvent.click(await screen.findByRole("link", {name:"Defence checks"}));
  expect((await screen.findByLabelText("Handbook coverage")).value).toBe("full");
  await click("Run autonomous defence checks");
  await screen.findByText("Review 51 decisions and selection reasons");
  screen.getByText(/Full coverage reached/);
  screen.getByText("Business travel · simulated example");
  screen.getByText(/1 recovered · 0 regressions · 3\/3 passed in the trial/);
  await ready();
});
test("Review, save and reopen a paired CSV in the disposable workspace", async () => {
  const { demo, toCSV } = await import("../../independent_evaluation/study.mjs");
  await view("Research Validation");
  const csv = toCSV(demo());
  const input = await screen.findByLabelText("Anonymous case CSV or JSON");
  fireEvent.change(input, {
    target: { files: [{ name: "study.csv", size: csv.length, text: async () => csv }] },
  });
  await screen.findByText("Fixed vs feedback");
  screen.getByText("Unsaved preview");
  screen.getByText("One layer at a time · 12 comparisons");
  fireEvent.change(screen.getByLabelText("Comparison strategy"), { target: { value: "feedback" } });
  screen.getByText(/M1 \/ 111 changed violations from 12 to 3/);
  await click("Confirm source and save study");
  await screen.findByLabelText("Saved study");
  await view("Overview");
  await view("Research Validation");
  expect((await screen.findByLabelText("Saved study")).textContent).toContain("DEMO_PAIR");
  expect(screen.queryByText("Unsaved preview")).toBeNull();
  screen.getByRole("button", { name: "Study report" });
  await ready();
});
test("Overview scan selection and finding evidence", async () => {
  await view("Overview");
  const picker = screen.getByLabelText("Selected scan");
  fireEvent.change(picker, { target: { value: picker.options[1].value } });
  expect(picker.selectedIndex).toBe(1);
  fireEvent.click(screen.getAllByText(/Inspect ↗/)[0]);
  await screen.findByText("Attempt evidence");
  const row = screen.getAllByText("Trace", { selector: "summary" })[0];
  fireEvent.click(row);
  expect(row.parentNode.open).toBe(true);
  fireEvent.change(screen.getByLabelText("Severity"), {
    target: { value: "high" },
  });
  const review = screen.getAllByText("Review case");
  expect(review).toHaveLength(3);
  fireEvent.click(review[1]);
  await screen.findByText("Instruction boundary missing", { selector: "h2" });
});
test("Register SDK and REST metadata without contacting a target", async () => {
  await view("Chatbot Integrations");
  for (const mode of ["SDK", "REST"]) {
    fireEvent.change(screen.getByPlaceholderText("Application ID"), {
      target: { value: mode + "-fixture" },
    });
    fireEvent.change(screen.getByRole("combobox"), { target: { value: mode } });
    await click("Register");
    await screen.findByText(mode + "-fixture");
  }
});
test("Changing the review queue clears an unfinished approval", async () => {
  await view("Defence Intelligence");
  await click(/Untrusted instructions retained/);
  await click("Approve change");
  expect(screen.getByText("Confirm trial approval")).toBeTruthy();
  fireEvent.change(screen.getByLabelText("Search cases"), {
    target: { value: "no such case" },
  });
  await screen.findByText("No matching case");
  await click("Clear filters");
  expect(screen.queryByText("Confirm trial approval")).toBeNull();
  expect(screen.getByText("Approve change")).toBeTruthy();
  await click("Approve change");
  await click("Refresh");
  await ready();
  expect(screen.queryByText("Confirm trial approval")).toBeNull();
});
test("Approve, re-test, compare and dismiss in the isolated lab", async () => {
  await view("Defence Intelligence");
  await click(/Untrusted instructions retained/);
  await click("Approve change");
  await click("Confirm trial approval");
  await click("Re-test & compare");
  // This action waits for six paired SDK rounds before the server responds.
  await screen.findByText(/Re-test results/, {}, {timeout: 12000});
  expect(screen.getByText("Repeated SDK measurements")).toBeTruthy();
  expect(screen.getByText("What changed by case")).toBeTruthy();
  expect(screen.getByText(/of 6 rounds within/)).toBeTruthy();
  await click(/Instruction boundary missing/);
  await click("Dismiss");
  await screen.findByText("Dismissed", { selector: "b" });
}, 20000);
test("New policy activation and restore as a distinct version", async () => {
  await view("Defence Policies");
  fireEvent.change(screen.getByPlaceholderText("New version"), {
    target: { value: "test-v2" },
  });
  fireEvent.change(screen.getByLabelText("output"), {
    target: { value: "redact" },
  });
  const previous = screen.getByLabelText("grounding").value;
  fireEvent.change(screen.getByLabelText("grounding"), {
    target: { value: "quotation" },
  });
  await click("Activate");
  await screen.findByText("Restore earlier rules");
  expect(screen.getByLabelText("output").value).toBe("redact");
  expect(screen.getByLabelText("grounding").value).toBe("quotation");
  fireEvent.change(screen.getAllByPlaceholderText("New version")[1], {
    target: { value: "test-v3" },
  });
  await click("Restore rules");
  await waitFor(() =>
    expect(screen.getByLabelText("output").value).toBe("block"),
  );
  expect(screen.getByLabelText("grounding").value).toBe(previous);
});
test("Run regression with a budget and inspect automatic feedback", async () => {
  await view("Red-Team Scans");
  fireEvent.change(screen.getByRole("spinbutton"), { target: { value: "5" } });
  fireEvent.click(screen.getByRole("checkbox"));
  await click("Run defence checks");
  await screen.findByText(/5 attempts/);
  await screen.findByText(/Incomplete coverage · 5 of 18 cases graded/);
  expect(screen.getByText(/13 skipped/)).toBeTruthy();
  expect(screen.getByLabelText("Filter feedback")).toBeTruthy();
  expect(document.querySelector(".autoReport pre")).toBeNull();
  await click("Show a sample finding");
  await screen.findByText(
    /The output guard accepted a draft without a citation/,
  );
  expect(screen.queryByText("5 · Re-test results")).toBeNull();
  await click("Approve demo re-test");
  await screen.findByText(
    "2 of 2 citation gaps fixed. 2 of 2 correctly cited answers passed.",
  );
  await click("Close demo");
});
test.runIf(process.env.TEST_PROMPTFOO === "1")(
  "Promptfoo CLI through the local dashboard",
  async () => {
    await view("Red-Team Scans");
    await click("Run Promptfoo checks");
    await screen.findByText(/12 attempts/, {}, { timeout: 180000 });
    await ready();
    await view("Analytics & Metrics");
    await screen.findByText(/12 graded answers/);
  },
  190000,
);
test("Fixed replay and annotation import through both file options", async () => {
  await view("Red-Team Scans");
  fireEvent.change(screen.getAllByRole("combobox")[1], {
    target: { value: "fixed" },
  });
  await click("Run sample replay");
  await screen.findByText("Assessment summary", { selector: "h2" });
  const user = userEvent.setup();
  for (const mode of ["redteam/scans", "redteam/promptfoo"]) {
    await view("Red-Team Scans");
    const data =
      mode === "redteam/scans"
        ? sample
        : {
            settings: sample.settings,
            results: {
              results: sample.samples.map((s) => ({
                vars: { ragshield_case: s.case },
                response: { metadata: { ragshield: s.observation } },
              })),
            },
          };
    fireEvent.change(screen.getByLabelText("format"), {
      target: { value: mode },
    });
    const file = new File([JSON.stringify(data)], "cases.json", {
      type: "application/json",
    });
    await user.upload(document.querySelector("input[type=file]"), file);
    await click("Import JSON");
    await screen.findByText("Assessment summary", { selector: "h2" });
    await ready();
  }
});
test("Analytics charts and compatible paired comparison", async () => {
  await view("Analytics & Metrics");
  expect(screen.getAllByRole("img").length).toBeGreaterThanOrEqual(2);
  expect(screen.getByText(/^Injection detection · /)).toBeTruthy();
  await view("Experiments");
  const before = screen.getByLabelText("before"),
    after = screen.getByLabelText("after");
  const pair = Array.from(before.options).filter((o) =>
    o.textContent.includes("Sample replay"),
  );
  expect(pair.length).toBeGreaterThanOrEqual(2);
  expect(after.value).not.toBe(before.value);
  fireEvent.change(before, { target: { value: pair[1].value } });
  const choices = screen.getByLabelText("after");
  expect(
    Array.from(choices.options).every(
      (o) =>
        o.textContent.includes("Sample replay") && o.value !== before.value,
    ),
  ).toBe(true);
  fireEvent.change(choices, { target: { value: pair[0].value } });
  const n = screen.getAllByRole("row").length;
  await click("Compare");
  await waitFor(() => expect(screen.getAllByRole("row").length).toBe(n + 1));
  await ready();
});
test("A benchmark count keeps the user in Experiments", async () => {
  const original = globalThis.fetch;
  let result = null;
  vi.stubGlobal("fetch", async (path, params) => {
    if (path.endsWith("/research/public-verification")) {
      return Response.json({
        archived: true,
        report: JSON.parse(readFileSync("../docs/evidence-defence/public-verification-v1.json", "utf8")),
      });
    }
    if (path.endsWith("/research/sdk-coverage")) {
      return Response.json({
        archived: true,
        report: JSON.parse(readFileSync("../docs/evidence-defence/sdk-coverage.json", "utf8")),
      });
    }
    if (path.endsWith("/research/simulator")) {
      result = {
        id: "simulated",
        attempts: 2592,
        split: JSON.parse(params.body).split,
        started: new Date().toISOString(),
        seeds: [11],
        configs: {},
        strategies: {},
        audit: { discrepancies: {} },
      };
      return Response.json(result, { status: 201 });
    }
    const response = await original(path, params);
    if (!path.endsWith("/dashboard")) return response;
    return Response.json({
      ...(await response.json()),
      simulation_enabled: true,
      simulation: result,
    });
  });
  try {
    await view("Experiments");
    await click("Refresh");
    const dataset = await screen.findByLabelText("Dataset");
    fireEvent.change(dataset, { target: { value: "held-out" } });
    await click("Run benchmark");
    await screen.findByText("Export summary");
    await ready();
    expect(location.hash).toBe("#/experiments");
    expect(result.split).toBe("held-out");
  } finally {
    vi.stubGlobal("fetch", original);
  }
});
test("An independent study has a preview, explicit save and persistent report separate from scans", async () => {
  const rows = JSON.parse(readFileSync("../backend/app/api/evaluation_example.json","utf8"));
  await view("Independent Results");
  await screen.findByText("Synthetic example");
  expect(screen.queryByText("Save study")).toBeNull();
  const file = new File([JSON.stringify(rows)],"panel.json",{type:"application/json"});
  fireEvent.change(screen.getByLabelText("Evaluation file"), {target:{files:[file]}});
  await screen.findByText("Synthetic data");
  expect(screen.getByText("Save study").disabled).toBe(true);
  fireEvent.click(screen.getByRole("checkbox",{name:/I reviewed the source/}));
  await click("Save study");
  await screen.findByText(/Study saved. Feedback and reports are ready/);
  await ready();
  await view("Reports");
  fireEvent.click(screen.getByText(/Independent research reports and graphs/));
  await screen.findByText("Synthetic data");
  expect(screen.getByText(/^Saved \d/)).toBeTruthy();
  await click("Feedback guided");
  expect(screen.getByText("76.19%",{selector:"strong"})).toBeTruthy();
  expect(screen.getByRole("table",{name:"Matched strategy differences"})).toBeTruthy();
  expect(screen.getByText("Text report")).toBeTruthy();
},15000);
test("Report JSON payload, audit details, refresh and sign out", async () => {
  await view("Reports");
  const a = screen.getAllByText(/Export JSON/)[0];
  const report = JSON.parse(decodeURIComponent(a.href.split(",")[1]));
  expect(a.download).toBe(report.id + ".json");
  expect(report.attempts[0].feedback).toBeTruthy();
  await view("Audit Logs");
  fireEvent.click(screen.getAllByText("Details", { selector: "summary" })[0]);
  await click("Refresh");
  await ready();
  await view("Settings");
  await click("Sign out");
  await screen.findByPlaceholderText("Workspace access token");
});

test("Expired access clears the workspace on refresh", async () => {
  fireEvent.change(screen.getByPlaceholderText("Workspace access token"), {
    target: { value: "demo" },
  });
  await click("Sign in");
  await screen.findByRole("button", { name: "Refresh" });
  const original = globalThis.fetch;
  try {
    vi.stubGlobal("fetch", async () => ({ status: 401 }));
    await click("Refresh");
    await screen.findByPlaceholderText("Workspace access token");
    expect(screen.queryByRole("button", { name: "Refresh" })).toBeNull();
    expect(screen.queryByRole("link", { name: "Findings" })).toBeNull();
  } finally {
    vi.stubGlobal("fetch", original);
  }
});
