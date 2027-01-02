// @vitest-environment jsdom
import React from "react";
import { afterEach, expect, test, vi } from "vitest";
import { cleanup, render, fireEvent, screen } from "@testing-library/react";
import ValidationLab, { reportText, readStudy } from "./ValidationLab";
import {
  CHANNEL,
  COMPANION,
  demo,
  toCSV,
} from "../../independent_evaluation/study.mjs";
import { receiveStudy } from "./EvaluationEvidence";

test("Only a matching window and exact origin can deliver a single preview", async () => {
  const sender = { postMessage: vi.fn() };
  const delivered = vi.fn(async () => {});
  const host = new EventTarget();
  const cleanup = receiveStudy(host, sender, delivered);
  const message = {
    channel: CHANNEL,
    type: "preview",
    body: JSON.stringify(demo()),
  };
  function send(origin, source) {
    const event = new Event("message");
    Object.assign(event, { origin, source, data: message });
    host.dispatchEvent(event);
  }
  send(COMPANION + ".invalid", sender);
  send(COMPANION, {});
  expect(delivered).toHaveBeenCalledTimes(0);
  send(COMPANION, sender);
  send(COMPANION, sender);
  await Promise.resolve();
  expect(delivered).toHaveBeenCalledTimes(1);
  expect(delivered).toHaveBeenCalledWith(demo());
  expect(sender.postMessage).toHaveBeenLastCalledWith(
    { channel: CHANNEL, type: "accepted" },
    COMPANION,
  );
  cleanup();
});

test("Paired CSV and JSON share the same preview path and research report", async () => {
  const data = demo();
  const raw = toCSV(data);
  expect(readStudy(raw, "csv")).toEqual(data);
  expect(() =>
    readStudy(raw.replace("synthetic", "independent"), "csv"),
  ).toThrow();
  const stats = {
    both: 4,
    neither: 7,
    feedback_only: 3,
    fixed_only: 2,
    delta_pp: 6.25,
    sign_p: 1,
  };
  const result = {
    ...data,
    metrics: [],
    fingerprint: "a".repeat(64),
    feedback: "Pair reviewed.",
    comparisons: [
      {
        model: "M1",
        mask: "111",
        security: stats,
        benign: stats,
        note: "Matched results.",
      },
    ],
  };
  const api = vi.fn(async (path) =>
    path === "research/validation" ? snapshot : result,
  );
  render(<ValidationLab admin api={api} />);
  const field = await screen.findByLabelText("Anonymous case CSV or JSON");
  fireEvent.change(field, {
    target: {
      files: [{ size: raw.length, name: "panel.csv", text: async () => raw }],
    },
  });
  expect(await screen.findByText("Fixed vs feedback")).toBeTruthy();
  expect(screen.getByText("Matched results.")).toBeTruthy();
  expect(api.mock.calls[1][1]).toEqual(data);
  expect(api).toHaveBeenCalledTimes(2);
  const text = reportText({ ...snapshot, studies: [result] });
  expect(text).toContain("Matched results.");
  expect(text).toContain("Feedback only");
  expect(text).not.toContain("case_id");
});

const template = {
  source: "synthetic",
  study: "S1",
  reviewer: "R1",
  dataset: "D1",
  strategy: "random",
  rows: ["000", "111"].flatMap((mask) =>
    ["benign", "security"].map((kind, i) => ({
      case_id: "C" + i,
      model: "M1",
      mask,
      kind,
      outcome: i ? "prevented" : "released",
      elapsed_ms: 250,
    })),
  ),
};

test("reject extra or duplicate fields before transmitting", () => {
  const raw = JSON.stringify(template);
  expect(readStudy(raw)).toEqual(template);
  expect(() =>
    readStudy(JSON.stringify({ ...template, prompt: "extra" })),
  ).toThrow();
  expect(() =>
    readStudy(raw.replace('"model":', '"model":"M0","model":')),
  ).toThrow();
});

test("case evidence stays in preview until approval", async () => {
  const result = {
    ...template,
    metrics: [],
    fingerprint: "a".repeat(64),
    feedback: "Paired trial.",
  };
  const api = vi.fn(async (path) =>
    path === "research/validation" ? snapshot : result,
  );
  render(<ValidationLab admin api={api} />);
  const field = await screen.findByLabelText("Anonymous case CSV or JSON");
  fireEvent.change(field, {
    target: {
      files: [{ size: 500, text: async () => JSON.stringify(template) }],
    },
  });
  const confirm = await screen.findByText("Confirm source and save study");
  expect(api.mock.calls).toHaveLength(2);
  fireEvent.click(confirm);
  expect(await screen.findByLabelText("Saved study")).toBeTruthy();
  expect(api.mock.calls[2]).toEqual([
    "research/validation/import",
    { study: template, fingerprint: result.fingerprint },
  ]);
});

afterEach(cleanup);
const snapshot = {
  checks: null,
  comparison: null,
  studies: [],
  samples: [],
  linked: true,
};
const checks = {
  run: 1,
  covered: 36,
  rows: [],
  feedback: "Synthetic holds recovered.",
  reviewed: 9,
  restored: 9,
  remaining: 0,
};
test("Only an explicit action sends a provider sample", async () => {
  const api = vi.fn(async (path) =>
    path.endsWith("/sample")
      ? {
          sequence: 1,
          elapsed_ms: 10,
          result: "wrong_engine",
          synthetic_case: "leave",
          utc: "2026-02-01",
        }
      : snapshot,
  );
  render(<ValidationLab admin api={api} />);
  const sample = await screen.findByText("Check free model");
  expect(api).toHaveBeenCalledTimes(1);
  fireEvent.click(sample);
  expect(await screen.findByText("0 / 1 verified")).toBeTruthy();
  expect(screen.getByText("wrong_engine")).toBeTruthy();
});
test("Autonomous checks run without contacting OpenRouter", async () => {
  const api = vi.fn(async (path) =>
    path.endsWith("/checks") ? checks : snapshot,
  );
  render(<ValidationLab admin api={api} />);
  fireEvent.click(await screen.findByText("Run autonomous defence checks"));
  expect(await screen.findByText(checks.feedback)).toBeTruthy();
  expect(api.mock.calls.map((c) => c[0])).toEqual([
    "research/validation",
    "research/validation/checks",
  ]);
  expect(api.mock.calls[1][1]).toEqual({ scope: "full" });
});
test("Quick run separates live policy feedback and the teaching example in both exports", async () => {
  const h = {
    policy: "v2",
    topics: 51,
    checked: 12,
    passed: 11,
    followups: 2,
    pending: ["travel"],
    cleared: [],
    stop: "budget",
    unavailable: 0,
    feedback: "One case needs review.",
    rows: [
      {
        article: "travel",
        title: "Business travel",
        outcome: "filter_held",
        status: "filter_held",
        reason: "Prior issue",
        note: "Review the matching rule.",
        repeat_result: "filter_held",
        alternate_result: "filter_held",
        questions: ["First wording?", "Another wording?"],
      },
    ],
  };
  const example = {
    confirmed: true,
    feedback: "Recovered in an isolated copy.",
    recovered: 1,
    compared: 3,
    regressed: 0,
    passed: 3,
    rows: [
      {
        article: "travel",
        initial: ["filter_held", "filter_held"],
        trial: ["pass", "pass"],
        questions: ["Trip?", "Travel?"],
      },
    ],
  };
  const result = { ...checks, handbook: h, example };
  const api = vi.fn(async (path) =>
    path.endsWith("/checks") ? result : snapshot,
  );
  render(<ValidationLab admin api={api} />);
  fireEvent.change(await screen.findByLabelText("Handbook coverage"), {
    target: { value: "quick" },
  });
  fireEvent.click(screen.getByText("Run autonomous defence checks"));
  expect(await screen.findByText(h.feedback)).toBeTruthy();
  expect(screen.getByText(example.feedback)).toBeTruthy();
  expect(
    screen.getAllByText("Review the matching rule.").length,
  ).toBeGreaterThan(0);
  expect(api.mock.calls[1][1]).toEqual({ scope: "quick" });
  const exported = reportText({ ...snapshot, checks: result });
  expect(exported).toContain("Review the matching rule.");
  expect(exported).toContain("SIMULATED BUSINESS TRAVEL");
  expect(exported).toContain("Another wording?");
});
test("Read-only exports label simulation and missing evidence", async () => {
  const data = { ...snapshot, checks };
  render(<ValidationLab admin={false} api={async () => data} />);
  expect(await screen.findByText(checks.feedback)).toBeTruthy();
  expect(screen.queryByText("Check free model")).toBeNull();
  expect(reportText(data)).toContain("Synthetic holds recovered.");
  expect(reportText(data)).toContain("No live samples");
});
