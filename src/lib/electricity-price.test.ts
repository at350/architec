import assert from "node:assert/strict";
import { test } from "node:test";

import { AVERAGE_USD_PER_KWH, electricityPrice } from "./electricity-price.ts";

test("uses the price on the bills", () => {
  const price = electricityPrice({ totalElectricity: 100_000, totalGas: 0, totalCost: 22_000 });
  assert.ok(Math.abs(price.usdPerKwh - 0.22) < 1e-9);
  assert.equal(price.fromBills, true);
});

test("does not include the cost of gas", () => {
  // 100,000 kWh at $0.20 and 5,000 therms at $1.
  const electricGasPriceRatio = 0.2 / 3.412 / (1 / 100);
  const price = electricityPrice({ totalElectricity: 100_000, totalGas: 5_000, totalCost: 25_000, electricGasPriceRatio });
  assert.ok(Math.abs(price.usdPerKwh - 0.2) < 1e-9);
});

test("uses the U.S. average if the bills have no electricity or no cost", () => {
  for (const [totalElectricity, totalCost] of [[0, 5_000], [100_000, 0]]) {
    const price = electricityPrice({ totalElectricity, totalGas: 5_000, totalCost });
    assert.deepEqual(price, { usdPerKwh: AVERAGE_USD_PER_KWH, fromBills: false });
  }
});

test("limits a price that is probably a reading error", () => {
  assert.equal(electricityPrice({ totalElectricity: 100, totalGas: 0, totalCost: 9_000 }).usdPerKwh, 0.4);
});
