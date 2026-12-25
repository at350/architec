import type { MonthlyBreakdown } from "./analysis";

// The same factors as in backend/app/analytics/prism.py.
const KBTU_PER_KWH = 3.412;
const KBTU_PER_THERM = 100;

const HEADER = ["Month", "Electricity (kWh)", "Gas (therms)", "Total energy (kBtu)", "Cost (USD)", "Unusual month"];

/** The monthly numbers of an audit as CSV text, with the units that are on the bills. */
export function monthlyCsv(months: MonthlyBreakdown[]): string {
  const rows = months.map((month) => [
    month.month,
    (month.electricKbtu / KBTU_PER_KWH).toFixed(0),
    (month.gasKbtu / KBTU_PER_THERM).toFixed(0),
    month.totalKbtu.toFixed(0),
    month.cost.toFixed(2),
    month.isAnomaly ? "yes" : "no",
  ]);
  return [HEADER, ...rows].map((row) => `${row.join(",")}\r\n`).join("");
}
