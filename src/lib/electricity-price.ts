import type { AnalysisResults } from "./analysis.ts";

/** U.S. average for commercial customers in 2025 (EIA). The backend uses the same value in analytics/costs.py. */
export const AVERAGE_USD_PER_KWH = 0.1341;
// A price out of this range is probably a reading error. The backend has the same limits.
const LOWEST_USD_PER_KWH = 0.05;
const HIGHEST_USD_PER_KWH = 0.4;
// Electricity costs about four times as much as gas for the same energy. Older audits do not have their own ratio.
const USUAL_PRICE_RATIO = 4;
const KBTU_PER_KWH = 3.412;
const KBTU_PER_THERM = 100;

type Bills = Pick<AnalysisResults, "totalElectricity" | "totalGas" | "totalCost" | "electricGasPriceRatio">;

/** The price of electricity on the bills, or the U.S. average if the bills do not show it. */
export function electricityPrice(bills: Bills): { usdPerKwh: number; fromBills: boolean } {
  const { totalElectricity, totalGas, totalCost } = bills;
  if (!(totalElectricity > 0 && totalCost > 0)) {
    return { usdPerKwh: AVERAGE_USD_PER_KWH, fromBills: false };
  }
  // The total cost is for all fuels. The ratio of the prices divides it.
  const electric = totalElectricity * KBTU_PER_KWH * (bills.electricGasPriceRatio ?? USUAL_PRICE_RATIO);
  const fuel = Math.max(totalGas, 0) * KBTU_PER_THERM;
  const price = (totalCost * electric) / (electric + fuel) / totalElectricity;
  return { usdPerKwh: Math.min(HIGHEST_USD_PER_KWH, Math.max(LOWEST_USD_PER_KWH, price)), fromBills: true };
}
