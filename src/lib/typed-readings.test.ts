import assert from "node:assert/strict";
import test from "node:test";

import { correctReading, EMPTY_MONTH, monthKey, readTypedMonths, toTypedMonths, yearEndingWith } from "./typed-readings.ts";

test("makes a year that crosses the end of a calendar year", () => {
  const months = yearEndingWith("2025-02");
  assert.equal(months.length, 12);
  assert.deepEqual([months[0], months[9], months[10], months[11]], ["2024-03", "2024-12", "2025-01", "2025-02"]);
  assert.equal(monthKey(new Date(2026, 0, 31), -1), "2025-12");
});

test("reads numbers with commas and a dollar sign, and leaves out empty months", () => {
  const { readings, message } = readTypedMonths(["2025-01", "2025-02"], {
    "2025-01": { kwh: "12,500", therms: "", cost: "$1,850.75" },
  });
  assert.equal(message, "");
  assert.deepEqual(readings, [{ month: "2025-01", kwh: 12500, therms: 0, peakKw: null, cost: 1850.75 }]);
});

test("names the month with an incorrect number", () => {
  for (const kwh of ["-5", "12 MWh", "1e99", ".", "1.234,5", "12,5", "1,23,456"]) {
    const { message, invalidFields } = readTypedMonths(["2025-01"], { "2025-01": { ...EMPTY_MONTH, kwh } });
    assert.equal(message, "Use only positive numbers, such as 12500 or 1,850.75, for January 2025.", kwh);
    assert.deepEqual(invalidFields, ["2025-01.kwh"]);
  }
});

test("asks for energy when a month has only a cost, or when there is nothing", () => {
  const costOnly = readTypedMonths(["2025-01"], { "2025-01": { ...EMPTY_MONTH, cost: "100" } });
  assert.match(costOnly.message, /electricity or the gas for January 2025/);
  assert.match(readTypedMonths(["2025-01"], {}).message, /one month or more/);
});

test("shows the readings of an audit as text, with the months that have no bill", () => {
  const reading = { kwh: 1200.5, therms: 0, peakKw: null, cost: 300 };
  const { months, values } = toTypedMonths([
    { ...reading, month: "2025-06" },
    { ...reading, month: "2023-01" },
  ]);
  assert.equal(months.length, 13);
  assert.deepEqual([months[0], months[1], months[12]], ["2023-01", "2024-07", "2025-06"]);
  assert.deepEqual(values["2025-06"], { kwh: "1200.5", therms: "", cost: "300" });
  assert.equal(readTypedMonths(months, values).readings.length, 2);
  assert.deepEqual(toTypedMonths([]).months, []);
});

test("keeps the hidden values of a month that did not change", () => {
  const saved = { month: "2025-01", kwh: 100, therms: 50, peakKw: null, cost: 80, peak_kw: 9, gas_cost: 60, other_fuels: { propane: 20 } };
  const { month, kwh, therms, peakKw, cost } = saved;
  assert.deepEqual(correctReading(saved, { month, kwh, therms, peakKw, cost }), { ...saved, confidence: 1 });
});

test("changes the parts of a month with its total", () => {
  const saved = { month: "2025-01", kwh: 100, therms: 50, peakKw: null, cost: 80, peak_kw: 9, gas_cost: 60, other_fuels: { propane: 20 } };
  const corrected = correctReading(saved, { month: "2025-01", kwh: 100, therms: 25, peakKw: null, cost: 80 });
  assert.deepEqual(corrected.other_fuels, { propane: 10 });
  assert.deepEqual([corrected.therms, corrected.electric_cost, corrected.gas_cost], [25, null, null]);

  const empty = { month: "2025-01", kwh: 100, therms: 0, peakKw: null, cost: 80 };
  assert.deepEqual(correctReading(saved, empty).other_fuels, {});
  assert.deepEqual(correctReading(undefined, empty).other_fuels, {});
});
