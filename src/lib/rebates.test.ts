import assert from "node:assert/strict";
import test from "node:test";

import { rebateLink } from "./rebates.ts";

test("finds the state in the usual address formats", () => {
  for (const address of [
    "2145 Sheridan Rd, Evanston, IL 60208",
    "2145 Sheridan Rd, Evanston, Illinois 60208, United States",
    "Tech, Sheridan Road, Evanston, Cook County, Illinois, 60208, United States",
  ]) {
    assert.deepEqual(rebateLink(address), {
      state: "Illinois",
      url: "https://programs.dsireusa.org/system/program/IL",
    });
  }
});

test("uses the last state, not a city with the name of a state", () => {
  assert.equal(rebateLink("1 Main St, Nevada, Missouri 64772")?.state, "Missouri");
  assert.equal(rebateLink("350 5th Ave, New York, NY 10118-0110")?.state, "New York");
});

test("returns null when the address has no state", () => {
  assert.equal(rebateLink("Washington Street"), null);
  assert.equal(rebateLink("10 Main St, Toronto, Canada"), null);
  assert.equal(rebateLink(""), null);
});
