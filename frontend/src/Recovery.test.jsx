// @vitest-environment jsdom
import React from "react";
import { readFileSync } from "node:fs";
import { test, expect } from "vitest";
import { render, fireEvent } from "@testing-library/react";
import Recovery from "./Recovery";

test("Recovered cases are visible with the metadata tie and all seeded runs", () => {
  const study = JSON.parse(
    readFileSync("../docs/evidence-defence/recovery-held-out.json", "utf8"),
  );
  const v = render(<Recovery study={study} />);
  expect(v.getByText(/tied the address-based control/)).toBeTruthy();
  fireEvent.click(v.getByText("Trace the 8 public follow-ups"));
  expect(v.getAllByRole("listitem")).toHaveLength(8);
  expect(
    decodeURIComponent(v.getByRole("link").href).split("\r\n"),
  ).toHaveLength(24);
  v.unmount();
});
