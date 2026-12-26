import assert from "node:assert/strict";
import { test } from "node:test";

import { describeSourceEnergy, describeWeatherFit, formatEmissions } from "./format.ts";

test("shows the emissions of electricity and gas", () => {
  assert.equal(
    formatEmissions(7000, 3000),
    "The energy use causes about 10,000 metric tons of CO₂ each year: 70% from electricity and 30% from gas.",
  );
  assert.match(formatEmissions(1, 1, "fuels") ?? "", /50% from fuels\.$/);
  assert.match(formatEmissions(4.26, 0) ?? "", /about 4\.3 metric tons.*100% from electricity and 0% from gas/);
});

test("shows no emissions for older audits", () => {
  assert.equal(formatEmissions(undefined, undefined), null);
  assert.equal(formatEmissions(null, null), null);
  assert.equal(formatEmissions(0, 0), null);
});

test("describes how well the weather model agrees with the bills", () => {
  assert.equal(describeWeatherFit(0.06, []), "The weather model agrees with the bills. The typical difference is 6%.");
  assert.match(describeWeatherFit(null, [], false), /too few bills/);
  assert.match(describeWeatherFit(0.4, []), /40% different from the bills, so the heating and cooling results are less accurate/);
  assert.match(describeWeatherFit(0.06, ["2025-04"]), /^Look at April 2025\. .* In the other months, the weather model agrees/);
  assert.equal(describeWeatherFit(undefined, []), "The audit found no unusual months.");
});

test("compares the source energy with similar buildings", () => {
  assert.match(describeSourceEnergy(360, 112.1) ?? "", /uses 3\.2 times the energy of a typical similar building\.$/);
  assert.match(describeSourceEnergy(80, 100) ?? "", /uses 20% less energy than a typical/);
  assert.match(describeSourceEnergy(102, 100) ?? "", /uses about the same energy as a typical/);
  assert.equal(describeSourceEnergy(undefined, undefined), null);
});
