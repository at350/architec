import type { ECMRecommendation } from "./audit-api";

type Upgrade = Pick<ECMRecommendation, "estimated_cost_range" | "estimated_savings_usd">;

/** The lowest and highest cost of a range such as "$5,000-$12,000", or null if it has no number. */
export function parseCostRange(range: string): [number, number] | null {
  const numbers = Array.from(range.matchAll(/\d[\d,]*/g)).map((match) => Number(match[0].replaceAll(",", "")));
  return numbers.length === 0 ? null : [numbers[0], numbers[1] ?? numbers[0]];
}

/**
 * The savings, cost and payback time of upgrades that are done together.
 *
 * The backend gives each upgrade its savings after the upgrades before it. Thus the sum never counts the same energy
 * two times. If the visitor leaves out an upgrade, the savings of the others can only become larger.
 */
export function totalUpgrades(upgrades: Upgrade[]) {
  const savings = upgrades.reduce((sum, upgrade) => sum + upgrade.estimated_savings_usd, 0);
  const costs = upgrades.map((upgrade) => parseCostRange(upgrade.estimated_cost_range) ?? [0, 0]);
  const lowCost = costs.reduce((sum, [low]) => sum + low, 0);
  const highCost = costs.reduce((sum, [, high]) => sum + high, 0);
  return { savings, lowCost, highCost, paybackYears: savings > 0 ? (lowCost + highCost) / 2 / savings : null };
}
