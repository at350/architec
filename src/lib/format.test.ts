import assert from "node:assert/strict";
import { test } from "node:test";

import { formatEmissions } from "./format.ts";

test("shows the emissions of electricity and gas", () => {
  assert.equal(
    formatEmissions(7000, 3000),
    "The energy use causes about 10,000 metric tons of CO₂ each year: 70% from electricity and 30% from gas.",
  );
  assert.match(formatEmissions(4.26, 0) ?? "", /about 4\.3 metric tons.*100% from electricity and 0% from gas/);
});

test("shows no emissions for older audits", () => {
  assert.equal(formatEmissions(undefined, undefined), null);
  assert.equal(formatEmissions(null, null), null);
  assert.equal(formatEmissions(0, 0), null);
});
