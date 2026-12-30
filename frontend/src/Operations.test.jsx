// @vitest-environment jsdom
import React from "react";
import { afterEach, expect, test, vi } from "vitest";
import { cleanup, fireEvent, render } from "@testing-library/react";
import Operations from "./Operations";
import WorkplaceEvidence from "./WorkplaceEvidence";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

test("shows aggregate activity and cancels polling when leaving analytics", async () => {
  vi.spyOn(document, "hidden", "get").mockReturnValue(false);
  const read = vi.fn().mockResolvedValue({
    requests: 11, limited: 1, errors: 2, active: 0, p95_upper_ms: 250, series: [4,7],
  });
  const view = render(<Operations read={read}/>);
  await view.findByText("≤ 250 ms");
  expect(view.getAllByRole("status")).toHaveLength(2);
  expect(read.mock.calls[0][0]).toBe("operations");
  view.unmount();
  expect(read.mock.calls[0][2].aborted).toBe(true);
});

test("does not show zeroes on an unreadable service", async () => {
  vi.spyOn(document, "hidden", "get").mockReturnValue(false);
  const view = render(<Operations read={async () => { throw Error(); }}/>);
  await view.findByRole("alert");
  expect(view.queryByText("Requests")).toBeNull();
});

test("shows a stalled window and keeps recovered answers out of remote counts", async () => {
  vi.spyOn(document, "hidden", "get").mockReturnValue(false);
  const sample = {
    requests:0, active:0, limited:0, errors:0, series:[],
    monitor:{state:"overdue", planned:11, observed:3, verified:1, within_10s:0, missed:1,
      local_verified:1,last_update:"2026-12-29T12:00:00Z",next_due:"2026-12-29T12:01:00Z",
      results:["pass","provider_timeout","missed"]},
    reviews:{human:{state:"one_received"},enterprise:{state:"pending"}}
  };
  const view=render(<Operations read={async()=>sample}/>);
  await view.findByText("Update overdue");
  expect(view.getByText("Verified remotely").parentElement.textContent).toBe("Verified remotely1");
  expect(view.getByText("Remote checks failed").parentElement.textContent).toBe("Remote checks failed1");
  view.getByText(/Waiting for the second reviewer/);
  view.getByText(/No employee results submitted/);
  fireEvent.click(view.getByText("View individual checks"));
  view.getByText("provider timeout");
});

test("keeps two human ratings and submitted aggregates distinct", async () => {
  vi.spyOn(document, "hidden", "get").mockReturnValue(false);
  const row={total:18,initial_correct:4,feedback_correct:10,retrieval_correct:8};
  const report={groups:{answer:row,decline:row},totals:{total:36,feedback_correct:20,retrieval_correct:16,
    feedback_only:4,retrieval_only:0,feedback_extra:8},difference_pp:11.11,paired:{sign_p:0.125}};
  const reviews={human:{state:"scored",rated:48,disputed:2,kappa:0.9,comparisons:{A:report,B:report}},
    enterprise:{state:"submitted",counts:report}};
  const view=render(<Operations read={async()=>({series:[],monitor:{state:"invalid"},reviews})}/>);
  await view.findByText(/disagreed on 2 of 48/);
  view.getByText(/could not be verified/);
  view.getByText(/Reviewer A · Feedback 20/);
  view.getByText(/Reviewer B · Feedback 20/);
  view.getByText(/Submitted counts · Feedback 20/);
  expect(view.getAllByText(/Two-sided paired p = 0.125/)).toHaveLength(3);
});

test("separates fresh and repeated questions, citations and unavailable facts", () => {
  const methods = Object.fromEntries(["initial","fixed","feedback","rank"].map(k=>[k,{correct:13,calls:0}]));
  const ok = { grade:"verified",citation:"Transport",excerpt:"Pass costs are covered." };
  const result = {initial:methods,repeat:methods,first_correct:1,repeat_correct:2,examples:[
    {question:"Is my pass covered?",original:ok,repeat:ok,expected:"covered"},
    {question:"Do points transfer?",original:{...ok,grade:"unsupported_answer"},repeat:{grade:"abstained"}},
  ]};
  const view = render(<WorkplaceEvidence result={result}/>);
  view.getByText("1/2");
  view.getByText("2/2");
  view.getByText(/Correctly declined/);
  fireEvent.change(view.getByRole("combobox"),{target:{value:"0"}});
  expect(view.getAllByText("Transport")).toHaveLength(2);
  view.getByText("Expected handbook detail · covered");
  view.rerender(<WorkplaceEvidence result={{...result,holdout:{...result,first_correct:0}}} />);
  fireEvent.click(view.getByText("20 policy details"));
  view.getByText("0/2");
  view.getByText(/Correctly declined/);
  fireEvent.click(view.getByText("24 workplace scenarios"));
  view.getByText("1/2");
});

test("distinguishes automatic feedback from repairs and provider evidence", () => {
  const methods=Object.fromEntries(["initial","feedback","rank","fixed"].map(k=>[k,{correct:1,calls:1,complete_topics:0}]));
  const decision={grade:"unsupported_answer",excerpt:"Public holiday dates",citation:"People"};
  const conditions={
    holiday:36,first_correct:0,repeat_correct:1,analysis:{methods,distinct_scheduled:1},
    examples:[{question:"Can I roll over a day?",original:decision,repeat:{grade:"abstained"},
      advice:"Check for carryover.",followup:"Does the day expire?",outcome:decision}],
    hosted:[{started:"test",verified:1,checks:[{topic:"holidays",seconds:2,model:"test-model",grade:"verified"}]}],
  };
  const view=render(<WorkplaceEvidence result={{initial:methods,repeat:methods,holdout:conditions,conditions}}/>);
  view.getByText("Automatic feedback");
  view.getByText(/Does the day expire/);
  view.getByText("36/36");
  fireEvent.click(view.getByText(/Recorded OpenRouter/));
  view.getByText("test-model");
  view.getByText("2 s");
  fireEvent.click(view.getByText("20 policy details"));
  expect(view.queryByText("test-model")).toBeNull();
});

test("shows the paired comparison and separates local recovery from verified service", () => {
  const methods=Object.fromEntries(["fixed","rank","feedback","earlier"].map(name=>[name,{correct:14,gained:[],lost:[],mean_correct_over_ties:13.5}]));
  const comparison={methods:{methods,initial_correct:12,topics:36,overlap:4,paired:{guided_only:["leave"],other_only:[],sign_p:1}},
    transfer:{size:16,first:8,repeat:10,gained:2,lost:0},
    start:"2026-01-01T00:00:00Z",sample:{planned:2,verified:1,local_verified:1,within_10s:1},
    observations:[{second:0,result:"pass",ms:1500},{second:60,result:"timeout",ms:50000,local:"pass"}]};
  const item={grade:"verified",excerpt:"Public fact"};
  const pilot={before:{methods,initial_correct:19,topics:24,overlap:5,paired:{sign_p:null}},repeat:24,gained:5,lost:0,alternates:[18,21,24]};
  const view=render(<WorkplaceEvidence result={{pilot,comparison,initial:{...methods,initial:{correct:1}},repeat:{...methods,initial:{correct:1}},examples:[{question:"What?",original:item,repeat:item}]}}/>);
  view.getByText(/No paired differences/);
  view.getByText(/Repeat after routing changes/);
  view.getByText(/18\/24 → 21\/24 → 24\/24/);
  view.getByText("Missed public facts first");
  fireEvent.click(view.getByText(/OpenRouter sampling/));
  view.getByText("Local only");
  view.getByText("1.5s");
});
