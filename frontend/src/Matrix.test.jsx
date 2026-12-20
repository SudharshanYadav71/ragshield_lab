// @vitest-environment jsdom
import React from "react";
import { readFileSync } from "node:fs";
import { expect, test } from "vitest";
import { render, fireEvent } from "@testing-library/react";
import Matrix from "./Matrix";

test("Synthetic matrix, exported counts and print view stay tied to one run", () => {
  const sdk_matrix = JSON.parse(
    readFileSync("../docs/evidence-defence/workplace-held-out.json", "utf8"),
  );
  const run = {
    id: "demo",
    split: "held-out",
    sdk_matrix,
    strategies: { fixed: { mean_sources: 11.85 } },
  };
  const view = render(<Matrix run={run} />);
  const download = (name) =>
    decodeURIComponent(view.getByRole("link", { name }).href.split(",")[1]);
  expect(download("CSV").split("\r\n")).toHaveLength(9);
  expect(download("TXT")).toContain("240 to 300");
  expect(view.container.querySelectorAll("meter")).toHaveLength(8);
  expect(document.querySelector(".matrixPrint").textContent).toContain(
    sdk_matrix.digest,
  );
  fireEvent.click(
    view.getByText("Review failed controls and suggested checks"),
  );
  expect(view.getByText(/Check that contact details/)).toBeTruthy();
  sdk_matrix.arms.D7.passed = 299;
  sdk_matrix.arms.D7.failed.integrity = 1;
  view.rerender(<Matrix run={run} />);
  expect(download("TXT")).toContain("240 to 299");
  expect(download("CSV")).toContain("D7,All three,300,299");
  expect(view.container.textContent).toContain("Check the article digest");
  view.unmount();
  expect(document.querySelector(".matrixPrint")).toBeNull();
});
