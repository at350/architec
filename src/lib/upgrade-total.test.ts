import assert from "node:assert/strict";
import test from "node:test";

import { parseCostRange, totalUpgrades } from "./upgrade-total.ts";

const controls = { estimated_cost_range: "$10,000-$30,000", estimated_savings_usd: 8000 };
const lights = { estimated_cost_range: "$4,000-$6,000", estimated_savings_usd: 2000 };

test("reads a cost range", () => {
  assert.deepEqual(parseCostRange("$141,000-$422,500"), [141000, 422500]);
  assert.deepEqual(parseCostRange("$900"), [900, 900]);
  assert.equal(parseCostRange("not known"), null);
});

test("adds the savings and the costs, and divides the middle cost by the savings", () => {
  assert.deepEqual(totalUpgrades([controls, lights]), { savings: 10000, lowCost: 14000, highCost: 36000, paybackYears: 2.5 });
  assert.equal(totalUpgrades([lights]).paybackYears, 2.5);
});

test("has no payback time without savings", () => {
  assert.deepEqual(totalUpgrades([]), { savings: 0, lowCost: 0, highCost: 0, paybackYears: null });
});
