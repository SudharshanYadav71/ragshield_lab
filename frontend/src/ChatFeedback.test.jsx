// @vitest-environment jsdom
import React from "react";
import { expect, test, vi } from "vitest";
import { act, fireEvent, render, screen } from "@testing-library/react";
import ChatFeedback from "./ChatFeedback";

test("finds the requested event locally and never falls back to an unrelated result", async () => {
  const api = vi.fn().mockResolvedValue([
    {id:2, time:"2026-12-21T04:01:00Z",data:{title:"Most recent",trace_id:"abcd1234"}},
    {id:1, time:"2026-12-21T04:00:00Z",data:{title:"Earlier event",trace_id:"fe0a1234"}},
  ]);
  const view = render(<ChatFeedback api={api}/>);
  await screen.findByText("Most recent");
  const search = screen.getByLabelText("Find a request ID");
  fireEvent.change(search,{target:{value:" FE0A "}});
  screen.getByText("Earlier event");
  screen.getByText("1 matching event");
  expect(screen.queryByText("Most recent")).toBeNull();
  fireEvent.change(search,{target:{value:"0000"}});
  screen.getByText(/No matching event/);
  expect(screen.queryByText("Earlier event")).toBeNull();
  fireEvent.click(screen.getByText("Clear filter"));
  screen.getByText("Most recent");
  expect(api.mock.calls.every(([url,body])=>/^chat-feedback(\?after=\d+)?$/.test(url) && body===undefined)).toBe(true);
  view.unmount();
});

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
        screening: {
          state: "trial_passed", first: "reference", changes: { sanitizer: "remove" },
          before: { question:true, reference:false, hierarchy:true, public_answer:true },
          after: { question:true, reference:true, hierarchy:true, public_answer:true },
          note: "Isolated trial passed.",
        },
        public_check: { state: "completed", note: "The approved quotation passed.",
          citation_review: { outcome: "held", note: "The uncited copy was held." },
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
    expect(screen.getByText("The uncited copy was held.")).toBeTruthy();
    expect(screen.getByText(/Remove flagged reference lines/)).toBeTruthy();
    expect(screen.getByText("Isolated trial passed.")).toBeTruthy();
    expect(screen.getByText("Review")).toBeTruthy();
    expect(screen.getAllByText("Passed")).toHaveLength(7);
    expect(screen.getByText(/People \/ Pay support/)).toBeTruthy();
    expect(screen.getByText("trace-123")).toBeTruthy();
    view.unmount();
    await vi.advanceTimersByTimeAsync(4000);
    expect(api).toHaveBeenCalledTimes(2);
  } finally {
    vi.useRealTimers();
  }
});

test.each([true, false])("keeps a held example separate from a later citation check (%s)", async eligible => {
  const api = vi.fn().mockResolvedValue([{
    id: 12, time: "2026-12-21T04:01:00Z",
    data: {title: "Pay records", public_check: {
      state: "completed", note: "Public answer held.",
      checks: [{topic: "Pay support", outcome: "filter_held"},
        {topic: "Leave", outcome: eligible ? "verified" : "filter_held"}],
      follow_up: {state: "reproduced", repeat: "filter_held", note: "Review the output filter.",
          alternate:"filter_held", alternate_note:"Both wordings reproduced the hold.",
        ...(eligible && {topic: "Leave", citation: {outcome: "held", note: "Uncited copy withheld."}})},
    }},
  }]);
  const view = render(<ChatFeedback api={api}/>);
  await screen.findByText("Recheck of Pay support");
  screen.getByText(/Repeat · Output filter held the quote/);
  screen.getByText("Review the output filter.");
    screen.getByText("Both wordings reproduced the hold.");
    expect(screen.getByText("Review the full handbook ↗").getAttribute("href")).toBe("#/research-validation");
  if (eligible) {
    screen.getByText("Separate citation check · Leave");
    screen.getByText(/original hold remains under review/);
  } else {
    screen.getByText(/citation comparison was skipped/);
    expect(screen.queryByText(/Separate citation check/)).toBeNull();
  }
  view.unmount();
});

test("shows the interrupted citation trial without claiming activation", async () => {
  const api = vi.fn().mockResolvedValue([{
    id: 21, time: "2027-01-02T04:01:00Z",
    data: { title: "Benefit needs evidence", public_check: {
      state: "completed", note: "Original verified.",
      checks: [{topic:"People / Wellness", outcome:"verified"}],
      citation_review: {outcome: "allowed", note: "Review the interrupted comparison.",
        confirmation: {state: "review", cases: [
          {topic:"People / Wellness", active_cited:"verified", active_uncited:"allowed",
           trial_cited:"verified", trial_uncited:"held"},
          {topic:"Finance / Expenses", active_cited:"unavailable", active_uncited:"skipped",
           trial_cited:"skipped", trial_uncited:"skipped"},
        ]}},
    }},
  }]);
  const view = render(<ChatFeedback api={api}/>);
  await screen.findByRole("table", { name: "Citation checks by department" });
  screen.getByText("Finance / Expenses");
  screen.getByText("Unavailable");
  expect(screen.getAllByText("Skipped")).toHaveLength(3);
  screen.getByText(/active policy has not changed/);
  view.unmount();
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
  expect(screen.getByText("scan-1")).toBeTruthy();
  view.unmount();
});

test("distinguishes attempted checks from graded outcomes on an incomplete run", async () => {
  const grade = {
    tp: 12, tn: 53, fp: 0, fn: 0, excluded: 5, failures: 0, mismatches: 0,
    findings: 5, follow_ups: 15, recall_interval: [75,100], fpr_interval: [0,7],
  };
  const api = vi.fn().mockResolvedValue([{
    id: 3, time: "2026-12-21T04:00:00Z", data: {
      title: "Personal leave balance", schedule: "New run",
      run: { state: "Incomplete", created: 1797828229, scan: "a123456789012345", completed: 70, total: 70, grade },
    },
  }]);
  const view = render(<ChatFeedback api={api} />);
  expect(await screen.findByText("70 / 70 attempted")).toBeTruthy();
  expect(screen.getByText("a12345678901")).toBeTruthy();
  expect(screen.getByText(/Only 65 checks could be graded/)).toBeTruthy();
  view.unmount();
});
