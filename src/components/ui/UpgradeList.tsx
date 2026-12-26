"use client";

import { useState } from "react";

import type { ECMRecommendation } from "@/lib/audit-api";
import { formatMoney, formatPayback } from "@/lib/format";
import { totalUpgrades } from "@/lib/upgrade-total";

/** The upgrades, largest savings first. The visitor selects some of them and sees their total. */
export function UpgradeList({ upgrades }: { upgrades: ECMRecommendation[] }) {
  const [removedIds, setRemovedIds] = useState<string[]>([]);
  const selected = upgrades.filter((upgrade) => !removedIds.includes(upgrade.recommendation_id));
  const total = totalUpgrades(selected);
  const largest = Math.max(upgrades[0]?.estimated_savings_usd ?? 0, 1);

  const toggle = (id: string) =>
    setRemovedIds((ids) => (ids.includes(id) ? ids.filter((other) => other !== id) : [...ids, id]));

  return (
    <>
      <p className="mt-1 text-body">Select the upgrades that you want to do. The total is below the list.</p>
      <ol className="mt-6 space-y-8">
        {upgrades.map((upgrade) => (
          <li key={upgrade.recommendation_id} className="grid gap-x-8 gap-y-3 md:grid-cols-[minmax(0,1fr)_18rem]">
            <div>
              <h3 className="text-lg font-semibold">
                <label className="flex cursor-pointer items-start gap-3">
                  <input
                    type="checkbox"
                    className="mt-1 h-5 w-5 shrink-0 accent-[var(--ink)]"
                    checked={!removedIds.includes(upgrade.recommendation_id)}
                    onChange={() => toggle(upgrade.recommendation_id)}
                  />
                  {upgrade.title}
                </label>
              </h3>
              <p className="mt-1 max-w-2xl pl-8 leading-relaxed text-body">{upgrade.description}</p>
            </div>
            <div className="pl-8 md:pl-0">
              <p className="tabular text-lg font-semibold">
                {formatMoney(upgrade.estimated_savings_usd)} <span className="font-normal text-body">a year</span>
              </p>
              <div
                className="mt-1.5 h-2 rounded-r-[3px] bg-[var(--chart-base)]"
                style={{ width: `${(upgrade.estimated_savings_usd / largest) * 100}%` }}
                aria-hidden
              />
              <p className="mt-2 text-sm text-body">
                Pays back in {formatPayback(upgrade.simple_payback_years).toLowerCase()}. Costs{" "}
                {upgrade.estimated_cost_range.replace("-", " to ")}.
              </p>
            </div>
          </li>
        ))}
      </ol>

      <div className="mt-8 border-t border-line pt-6" role="status">
        {selected.length > 0 ? (
          <>
            <p className="tabular text-lg font-semibold">
              {selected.length === 1 ? "1 selected upgrade" : `${selected.length} selected upgrades`}:{" "}
              {formatMoney(total.savings)} <span className="font-normal text-body">a year</span>
            </p>
            <p className="mt-1 text-body">
              {total.paybackYears !== null && `Pays back in ${formatPayback(total.paybackYears)}. `}
              Costs {formatMoney(total.lowCost)} to {formatMoney(total.highCost)}.
            </p>
          </>
        ) : (
          <p className="text-body">Select one upgrade or more to see the total.</p>
        )}
      </div>
      {removedIds.length > 0 && selected.length > 0 && (
        <p className="mt-2 max-w-2xl text-sm text-body">
          The savings of each upgrade are for all upgrades together. With fewer upgrades, the savings can be larger than this
          total.
        </p>
      )}
    </>
  );
}
