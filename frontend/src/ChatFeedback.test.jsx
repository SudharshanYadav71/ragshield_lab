// @vitest-environment jsdom
import React from "react";
import { expect, test, vi } from "vitest";
import { act, fireEvent, render, screen } from "@testing-library/react";
import ChatFeedback from "./ChatFeedback";

test("receives chat events without a scan and stops polling on exit", async () => {
  const api = vi.fn().mockResolvedValueOnce([]).mockResolvedValue([
    {
      id: 1,
      time: "2026-12-21T04:00:00Z",
      data: {
        title: "Pay records",
        layer: "Handbook access",
        policy: "v2",
        trace_id: "trace-123",
        reason: "No article was retrieved.",
        advice: "Keep this restriction.",
        public_check: { state: "completed", note: "The approved quotation passed.",
          checks: [{topic:"People / Pay support",outcome:"verified"}] },
      },
    },
  ]);
  vi.useFakeTimers();
  try {
    const view = render(<ChatFeedback api={api} />);
    await act(() => vi.advanceTimersByTimeAsync(1));
    expect(screen.getByText(/No events yet/)).toBeTruthy();
    await act(() => vi.advanceTimersByTimeAsync(350));
    expect(api.mock.calls.map(([path]) => path)).toEqual(["chat-feedback","chat-feedback?after=0"]);
    expect(screen.getByText("Pay records")).toBeTruthy();
    expect(screen.getByText("Quotation verified")).toBeTruthy();
    expect(screen.getByText(/People \/ Pay support/)).toBeTruthy();
    expect(screen.getByText("trace-123")).toBeTruthy();
    view.unmount();
    await vi.advanceTimersByTimeAsync(4000);
    expect(api).toHaveBeenCalledTimes(2);
  } finally {
    vi.useRealTimers();
  }
});

test("links a completed regression to its checks and findings", async () => {
  const open = vi.fn();
  const grade = {
    precision: 100, recall: 50, f1: 66.67, fnr: 50,
    recall_interval: [10, 90], fpr_interval: [0, 70],
    failures: 1, findings: 1, fp: 0, mismatches: 0, excluded: 0, follow_ups: 2,
  };
  const api = vi.fn().mockResolvedValue([{
    id: 2, time: "2026-12-21T04:00:00Z",
    data: { title: "Pay records", schedule: "New run",
      run: { state: "Complete", created: 1797828229, scan: "scan-1", grade } },
  }]);
  const view = render(<ChatFeedback api={api} open={open} />);
  fireEvent.click(await screen.findByText("View checks"));
  fireEvent.click(screen.getByText("Review findings"));
  expect(open.mock.calls).toEqual([["scan-1", false], ["scan-1", true]]);
  expect(screen.getByText(/F1 66.7%/)).toBeTruthy();
  view.unmount();
});
