// @vitest-environment jsdom
import React from "react";
import { afterEach, expect, test, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { readFileSync } from "node:fs";
import IndependentResults from "./IndependentResults";
import { csvTemplate, parseEvaluation } from "./evaluationFile";

const rows = JSON.parse(readFileSync("../backend/app/api/evaluation_example.json","utf8"));
const fields = csvTemplate(rows);
const report = {
  id:"4a2d6020", info:rows[0], rows, version:"aggregate-v1", comparisons:[],
  feedback:["The panel is synthetic."], formulas:["Example formula"],text:"Example report",
  metrics:["Baseline","All three layers"].map((label,i)=>({
    label:"Fixed · "+label,strategy:"fixed",layers:i?"all":"baseline",
    asr:{pct:i?4:18,count:i?4:18,graded:100,unresolved:0,interval:[1,21]},
    fpr:{pct:null,count:0,graded:0,unresolved:0,interval:[null,null]},
    feedback:[i?"Policy feedback":"Baseline feedback"],
    mean_ms:null,p95_ms:null,timed:0,overhead_pct:null,
  })),
};
const mockApi = () => vi.fn(async path => {
  if(path.endsWith("/example") || path.endsWith("/preview")) return report;
  if(path==="research/evaluations") return {items:[],next:null};
  throw Error("Unexpected request");
});
afterEach(()=>{cleanup();vi.restoreAllMocks();});

test("the JSON and CSV templates preserve numbers, blank timings and order",()=>{
  expect(parseEvaluation(JSON.stringify(rows),"panel.JSON")).toEqual(rows);
  expect(parseEvaluation("\ufeff"+fields,"panel.csv")).toEqual(rows);
  expect(parseEvaluation(fields.replaceAll("fixed",'"fixed"'),"data.csv")).toEqual(rows);
  const noTime=[{...rows[0],timed:0,mean_ms:null,p95_ms:null}];
  expect(parseEvaluation(csvTemplate(noTime),"data.csv")).toEqual(noTime);
});

test("invalid or extra fields never reach the server", async ()=>{
  const api=mockApi();
  render(<IndependentResults api={api} admin/>);
  await screen.findByText("Synthetic example");
  fireEvent.change(screen.getByLabelText("Evaluation file"),{target:{files:[new File([fields.replace("study_id","prompt")],"file.csv")]}});
  await screen.findByRole("alert");
  expect(api).toHaveBeenCalledTimes(2);
  expect(screen.queryByText("Save study")).toBeNull();
  expect(screen.queryByText("Automatic feedback")).toBeNull();
  expect(()=>parseEvaluation('[{"evidence":"independent",'+JSON.stringify(rows[0]).slice(1)+']',"r.json")).toThrow();
  expect(()=>parseEvaluation(fields.replace("STUDY-001","raw content"),"r.csv")).toThrow();
  expect(()=>parseEvaluation(fields.replace("100,18","100,=SUM(1)"),"r.csv")).toThrow();
  expect(()=>parseEvaluation(fields.replace("security_total","successful"),"r.csv")).toThrow();
});

test("CSV preview uses only parsed rows and discard resets the confirmation",async()=>{
  const api=mockApi();
  render(<IndependentResults api={api} admin/>);
  await screen.findByText("Synthetic example");
  const input=screen.getByLabelText("Evaluation file");
  const upload=()=>fireEvent.change(input,{target:{files:[new File([fields],"file.csv")]}});
  upload();
  await screen.findByText("Save study");
  expect(api).toHaveBeenLastCalledWith("research/evaluations/preview",{rows},expect.anything());
  fireEvent.click(screen.getByRole("checkbox"));
  fireEvent.click(screen.getByText("Discard preview"));
  upload();
  expect((await screen.findByText("Save study")).disabled).toBe(true);
});

test("readers can explore feedback and reports without upload controls",async()=>{
  render(<IndependentResults api={mockApi()} admin={false}/>);
  await screen.findByText("Policy feedback");
  expect(screen.queryByLabelText("Evaluation file")).toBeNull();
  const timing=screen.getByRole("region",{name:"Response time"});
  expect(within(timing).getByText(/No timing data/)).toBeTruthy();
  const chart=screen.getByRole("region",{name:"Outcome rates"});
  fireEvent.click(within(chart).getByRole("button",{name:/Fixed · Baseline/}));
  expect(screen.getByText("Baseline feedback")).toBeTruthy();
  expect(screen.queryByRole("table",{name:"Matched strategy differences"})).toBeNull();
  const print=vi.spyOn(window,"print").mockImplementation(()=>{});
  fireEvent.click(screen.getByText("Print / PDF"));
  expect(print).toHaveBeenCalledTimes(1);
});

test("history paging opens stored results and keeps the source label visible",async()=>{
  const api=mockApi().mockImplementation(async path=>{
    if(path.endsWith("/example")) return report;
    if(path.endsWith("evaluations")) return {items:[{event:7,...rows[0]}],next:7};
    if(path.endsWith("before=7")) return {items:[{event:1,...rows[0],study_id:"STUDY-999"}],next:null};
    return {...report,info:{...report.info,study_id:path.endsWith("/1")?"STUDY-999":"STUDY-001"},saved_at:"2026-01-16T12:00:00Z"};
  });
  render(<IndependentResults api={api} admin/>);
  fireEvent.click(await screen.findByText("Load older studies"));
  await waitFor(()=>expect(screen.queryByText("Load older studies")).toBeNull());
  fireEvent.change(screen.getByLabelText("Study history"),{target:{value:"1"}});
  await screen.findByText("STUDY-999");
  expect(screen.getByText("Synthetic data")).toBeTruthy();
});
