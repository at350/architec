import type { MonthlyBreakdown } from "./analysis";

// The same factors as in backend/app/analytics/prism.py.
const KBTU_PER_KWH = 3.412;
const KBTU_PER_THERM = 100;

/**
 * The monthly numbers of an audit as CSV text, with the units that are on the bills.
 * `fuelName` is "Fuels" for a building that uses fuel oil, propane or steam.
 */
export function monthlyCsv(months: MonthlyBreakdown[], fuelName = "Gas"): string {
  const header = ["Month", "Electricity (kWh)", `${fuelName} (therms)`, "Total energy (kBtu)", "Cost (USD)", "Unusual month"];
  const rows = months.map((month) => [
    month.month,
    (month.electricKbtu / KBTU_PER_KWH).toFixed(0),
    (month.gasKbtu / KBTU_PER_THERM).toFixed(0),
    month.totalKbtu.toFixed(0),
    month.cost.toFixed(2),
    month.isAnomaly ? "yes" : "no",
  ]);
  return [header, ...rows].map((row) => `${row.join(",")}\r\n`).join("");
}
