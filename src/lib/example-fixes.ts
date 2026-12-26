import type { BuildingSystem } from "@/components/site/XrayBuilding";
import type { ECMRecommendation } from "@/lib/audit-api";

export type ExampleFix = {
  label: string;
  system: BuildingSystem;
  savings: number;
  costRange: string;
  paybackYears: number | null;
};

/** The building system and a short name for each upgrade that the example audit can have. */
const FIXES: Array<{ match: string; system: BuildingSystem; label: string }> = [
  { match: "retro-commissioning", system: "air", label: "Fan schedules" },
  { match: "Cooling", system: "power", label: "Cooling system" },
  { match: "Heating", system: "heat", label: "Boilers" },
  { match: "Demand", system: "power", label: "Peak demand" },
  { match: "Steam", system: "steam", label: "Steam pipes" },
];

/** The upgrades of the example audit for the landing page, with the largest savings first. */
export function exampleFixes(recommendations: ECMRecommendation[]): ExampleFix[] {
  return FIXES.flatMap(({ match, system, label }) => {
    const upgrade = recommendations.find((item) => item.title.includes(match));
    if (!upgrade) return [];
    return [
      {
        label,
        system,
        savings: upgrade.estimated_savings_usd,
        costRange: upgrade.estimated_cost_range.replace("-", " to "),
        paybackYears: upgrade.simple_payback_years,
      },
    ];
  }).sort((a, b) => b.savings - a.savings);
}
