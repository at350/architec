import assert from "node:assert/strict";
import test from "node:test";

import { monthlyCsv } from "./monthly-csv.ts";

const january = {
  month: "2025-01",
  label: "2025-01",
  electricKbtu: 3412,
  gasKbtu: 5000,
  totalKbtu: 8412,
  cost: 1234.5,
  isAnomaly: true,
};

test("writes one row for each month, in the units of the bills", () => {
  assert.equal(
    monthlyCsv([january, { ...january, month: "2025-02", isAnomaly: false }]),
    "Month,Electricity (kWh),Gas (therms),Total energy (kBtu),Cost (USD),Unusual month\r\n" +
      "2025-01,1000,50,8412,1234.50,yes\r\n" +
      "2025-02,1000,50,8412,1234.50,no\r\n",
  );
});

test("does not put thousands separators in large numbers", () => {
  const csv = monthlyCsv([{ ...january, totalKbtu: 26247213.69 }]);
  assert.match(csv, /,26247214,/);
});

test("names the fuels of a building that does not use only gas", () => {
  assert.match(monthlyCsv([january], "Fuels"), /,Fuels \(therms\),/);
});
