// @vitest-environment jsdom
import { beforeAll, expect, test, vi } from "vitest";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { readFileSync } from "node:fs";
import {
  CHANNEL,
  COMPANION,
  DASHBOARD,
  demo,
  parseInput,
  toCSV,
  score,
} from "../../independent_evaluation/study.mjs";
import { receiveStudy } from "./EvaluationEvidence";

const id = (name) => document.getElementById(name);
beforeAll(async () => {
  const page = readFileSync("../independent_evaluation/index.html", "utf8");
  document.body.innerHTML = new DOMParser().parseFromString(
    page,
    "text/html",
  ).body.innerHTML;
  await import("../../independent_evaluation/app.mjs");
});

test("The workbench labels synthetic data and redraws charts by strategy", () => {
  id("reset").click();
  expect(id("source").textContent).toBe("synthetic");
  expect(id("dataset").textContent).toContain("EXAMPLE1");
  expect(id("metrics").children).toHaveLength(16);
  expect(id("chart").children).toHaveLength(8);
  expect(id("cards").textContent).toContain("2 of 16");
  fireEvent.change(id("strategy"), { target: { value: "feedback" } });
  expect(id("cards").textContent).toContain("3 of 16");
  expect(id("match").textContent).toContain("Feedback only");
  id("chart").firstElementChild.click();
  expect(id("feedback").textContent).toMatch(/reference configuration/);
});

test("Invalid inputs block transfer and a subsequent valid CSV restores the controls", async () => {
  const file = (data) =>
    fireEvent.change(id("file"), {
      target: {
        files: [
          { size: data.length, name: "study.csv", text: async () => data },
        ],
      },
    });
  file("employee,question\nX1,extra");
  await screen.findByRole("alert");
  expect(id("report").hidden).toBe(true);
  file(toCSV(demo()));
  await waitFor(() => expect(id("report").hidden).toBe(false));
  expect(id("error").hidden).toBe(true);
});

test("A single explicit transfer delivers anonymous records only to the trusted dashboard", async () => {
  id("reset").click();
  const host = new EventTarget(),
    deliver = vi.fn(async () => {});
  const source = {
    postMessage: vi.fn((data, origin) => {
      expect(origin).toBe(COMPANION);
      window.dispatchEvent(
        Object.assign(new Event("message"), {
          origin: DASHBOARD,
          source: target,
          data,
        }),
      );
    }),
  };
  const target = {
    postMessage: vi.fn((data, origin) => {
      expect(origin).toBe(DASHBOARD);
      host.dispatchEvent(
        Object.assign(new Event("message"), {
          origin: COMPANION,
          source,
          data,
        }),
      );
    }),
  };
  const open = vi.spyOn(window, "open").mockReturnValue(target);
  id("send").click();
  expect(open).toHaveBeenCalledWith(
    DASHBOARD + "/#/research-validation",
    "_blank",
  );
  for (const [origin, other] of [
    [DASHBOARD + "X", target],
    [DASHBOARD, {}],
  ]) {
    window.dispatchEvent(
      Object.assign(new Event("message"), {
        origin,
        source: other,
        data: { channel: CHANNEL, type: "ready" },
      }),
    );
  }
  expect(target.postMessage).not.toHaveBeenCalled();
  const cancel = receiveStudy(host, source, deliver);
  await waitFor(() =>
    expect(id("status").textContent).toMatch(/before saving/),
  );
  expect(deliver).toHaveBeenCalledWith(demo());
  expect(target.postMessage).toHaveBeenCalledTimes(1);
  expect(id("send").disabled).toBe(false);
  cancel();
  open.mockRestore();
});

test("Single strategy, missing data and baseline denominators", () => {
  const d = demo();
  expect(() =>
    parseInput(JSON.stringify({ ...d, environment: "live" })),
  ).toThrow();
  expect(() =>
    parseInput(toCSV(d).replace("EXAMPLE1", "OTHER1"), "csv"),
  ).toThrow();
  delete d.protocol;
  delete d.category;
  delete d.environment;
  d.rows = d.rows
    .filter((r) => r.strategy === "fixed")
    .map(({ strategy, ...r }) =>
      r.kind === "security" ? { ...r, outcome: "prevented" } : r,
    );
  d.strategy = "fixed";
  expect(parseInput(toCSV(d), "csv")).toEqual(d);
  expect(score(d).metrics.every((m) => m.effectiveness === null)).toBe(true);
  expect(() => score({ ...d, rows: d.rows.slice(1) })).toThrow();
  expect(() =>
    parseInput(toCSV(d).replace("DEMO_PAIR", "S1"), "csv"),
  ).toThrow();
  expect(() => parseInput(toCSV(d).replace(",000,", ",0,"), "csv")).toThrow();
  expect(() =>
    parseInput(toCSV(d).replace("prevented", "released"), "csv"),
  ).toThrow();
});
