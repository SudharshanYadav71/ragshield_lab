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
