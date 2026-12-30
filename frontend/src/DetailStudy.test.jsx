// @vitest-environment jsdom
import React from "react";
import { afterEach,expect,test,vi } from "vitest";
import { render,cleanup,fireEvent } from "@testing-library/react";
import DetailStudy from "./DetailStudy";

afterEach(cleanup);

const methods=Object.fromEntries(["feedback","retrieval","reference","fixed"].map(k=>[k,{correct:47,calls:12,gains:[],losses:[]}]));
const view={initial:44,shared:10,methods,paired:{guided_only:["a","b"],other_only:["c"],sign_p:1}};
const archive={
  id:"first",topics:51,followups:23,ranges:70,held:0,started:"2026-12-30T06:00:00Z",
  full:view,preview:{...view,initial:2},
  examples:[
    {topic:"Print",question:"Printer? Expiry?",quote:"Laptop",proof:{article:"equipment",first:1,last:2},
      selected:true,ranked:true,initial:false,followup:"When? Which printer?",replacement:"12 hours",outcome:true,cues:[20,0]},
    {topic:"People",question:"Leave balance page?",quote:"Time off",
      selected:true,ranked:false,initial:true,followup:"Where?",replacement:"",outcome:false,cues:[50,60]}
  ],
};
test("explains replacements, losses and the separate display simulation",()=>{
  const page=render(<DetailStudy archive={archive} admin={false}/>);
  expect(page.queryByText("Run two-detail check")).toBeNull();
  page.getByText("Both details confirmed on recheck");
  page.getByText(/Verified quotation · equipment/);
  fireEvent.change(page.getByRole("combobox"),{target:{value:"1"}});
  page.getByText(/Regression · Review/);
  fireEvent.click(page.getByText("One-sentence simulation"));
  page.getByText("2/51");
  expect(page.queryByRole("combobox")).toBeNull();
});

test("starts the fixed local comparison and separates later runs from the original", async()=>{
  const act=vi.fn().mockResolvedValue({two_details:{}});
  const latest={...archive,id:"repeat",full:{...view,initial:51}};
  const page=render(<DetailStudy admin archive={archive} latest={latest} act={act}/>);
  fireEvent.click(page.getByText("Original study"));
  page.getByText("44/51");
  fireEvent.click(page.getByText("Run two-detail check"));
  await page.findByText("51/51");
  expect(act).toHaveBeenCalledWith("research/followups",{source:"two-details"});
  expect(act).toHaveBeenCalledTimes(1);
});
