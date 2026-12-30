// @vitest-environment jsdom
import React from "react";
import { afterEach, test, expect, vi } from "vitest";
import { cleanup, fireEvent, render } from "@testing-library/react";
import PublicHolds from "./PublicHolds";
import report from "../../docs/evidence-defence/public-holds.json";

afterEach(cleanup);

const study = {
  report, archived:true, groups:{ primary:["people","manager"], additional:["training"] },
  names: {leave:"Annual leave", commute:"Commuting"},
};

test("chart uses additional holds only and switches settings with distinct denominators",()=>{
  const page=render(<PublicHolds study={study} admin={false}/>);
  expect(page.queryByText("Compare false blocks")).toBeNull();
  page.getByText("65 / 127");
  page.getByText("28 / 127");
  fireEvent.change(page.getByRole("slider"),{target:{value:"1"}});
  expect(page.getByRole("progressbar", {name:"Feedback guided"}).value).toBe(8);
  expect(page.getByRole("progressbar", {name:"Rank once"}).value).toBe(8);
  page.getByText(/Starting incident · Annual leave/);
  fireEvent.change(page.getByLabelText("Selection method"),{target:{value:"fixed"}});
  page.getByText(/1 of 8 follow-ups/);
  fireEvent.click(page.getByText("Additional settings"));
  page.getByText("10 / 12");
  expect(page.getByRole("slider").value).toBe("8");
});

test("only a preconfigured comparison can run and an unavailable study has no scores",async()=>{
  const act=vi.fn().mockResolvedValue({});
  const page=render(<PublicHolds study={{unavailable:true}} admin act={act}/>);
  page.getByRole("alert");
  expect(page.queryByRole("slider")).toBeNull();
  fireEvent.click(page.getByText("Compare false blocks"));
  expect(act).toHaveBeenCalledWith("research/followups",{source:"public-holds"});
  expect(act).toHaveBeenCalledTimes(1);
});
