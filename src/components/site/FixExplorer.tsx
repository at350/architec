"use client";

import { Plus } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { XrayBuilding, type BuildingSystem } from "@/components/site/XrayBuilding";
import type { ECMRecommendation } from "@/lib/audit-api";
import { formatMoney, formatPayback } from "@/lib/format";
import { totalUpgrades } from "@/lib/upgrade-total";

/** The building system and the plain words for each upgrade in the example audit. */
const STORY: Array<{ match: string; system: BuildingSystem; title: string; text: string }> = [
  {
    match: "retro-commissioning",
    system: "air",
    title: "Reset the schedules and controls",
    text: "Fans and air handlers often run nights and weekends because nobody has touched the settings in years. Engineers call this fix retro-commissioning. It mostly uses equipment you already own.",
  },
  {
    match: "Cooling",
    system: "power",
    title: "Tune the cooling system",
    text: "Run chillers and fans in the right order and stop overcooling rooms. This brings down the summer electric bill.",
  },
  {
    match: "Heating",
    system: "heat",
    title: "Tune the boilers",
    text: "Lower the water temperature on mild days and fix valves that no longer close. Heating is 64% of the energy this building uses.",
  },
  {
    match: "Demand",
    system: "power",
    title: "Stagger the big equipment",
    text: "Utilities charge extra for your highest peak of the month. Starting large motors one at a time keeps that peak down.",
  },
  {
    match: "Steam",
    system: "steam",
    title: "Fix steam traps and pipe insulation",
    text: "Old steam systems lose heat in the pipes before it reaches a room. Replacing failed traps and bare insulation stops most of that.",
  },
];

/** The fixes from the example audit. The visitor opens one, and the building shows the parts that it covers. */
export function FixExplorer({ recommendations }: { recommendations: ECMRecommendation[] }) {
  const [openIndex, setOpenIndex] = useState(0);
  const [isSeen, setIsSeen] = useState(false);
  const panelRef = useRef<HTMLDivElement>(null);

  const fixes = STORY.flatMap((story) => {
    const upgrade = recommendations.find((item) => item.title.includes(story.match));
    return upgrade ? [{ ...story, upgrade }] : [];
  }).sort((a, b) => b.upgrade.estimated_savings_usd - a.upgrade.estimated_savings_usd);
  const total = totalUpgrades(fixes.map((fix) => fix.upgrade));
  const largest = fixes[0]?.upgrade.estimated_savings_usd ?? 1;

  // The walls become clear when the visitor gets here, and not before.
  useEffect(() => {
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setIsSeen(true);
          observer.disconnect();
        }
      },
      { rootMargin: "0px 0px -45% 0px" },
    );
    if (panelRef.current) observer.observe(panelRef.current);
    return () => observer.disconnect();
  }, []);

  return (
    <div
      ref={panelRef}
      className="grid overflow-clip rounded-2xl border border-white/12 bg-ink-raised lg:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)]"
    >
      <XrayBuilding
        system={isSeen ? (fixes[openIndex]?.system ?? "solid") : "solid"}
        className="sticky top-16 z-10 h-[38svh] border-b border-white/12 bg-ink lg:relative lg:top-0 lg:order-2 lg:h-auto lg:min-h-[42rem] lg:border-b-0 lg:border-l"
      />

      <div className="flex flex-col">
        <ul className="flex-1">
          {fixes.map(({ title, text, upgrade }, index) => {
            const isOpen = index === openIndex;
            return (
              <li key={upgrade.recommendation_id} className="border-b border-white/12">
                <h3>
                  <button
                    type="button"
                    aria-expanded={isOpen}
                    aria-controls={`fix-${index}`}
                    onClick={() => setOpenIndex(index)}
                    className="group w-full cursor-pointer px-5 pb-4 pt-5 text-left transition-colors hover:bg-white/4 focus-visible:-outline-offset-3 sm:px-7 sm:pt-6"
                  >
                    <span className="flex items-baseline justify-between gap-4">
                      <span className="text-lg font-semibold">{title}</span>
                      <span className="flex items-center gap-3">
                        <span className="tabular whitespace-nowrap font-semibold">
                          {formatMoney(upgrade.estimated_savings_usd)}
                          <span className="font-normal text-white/70"> / yr</span>
                        </span>
                        <Plus
                          aria-hidden
                          className={`size-4 text-white/70 transition-transform duration-300 ${isOpen ? "rotate-45 opacity-0" : ""}`}
                        />
                      </span>
                    </span>
                    <span className="mt-4 block h-1 rounded-full bg-white/10">
                      <span
                        className={`block h-full rounded-full transition-colors duration-300 ${isOpen ? "bg-heat" : "bg-white/35 group-hover:bg-white/60"}`}
                        style={{ width: `${(upgrade.estimated_savings_usd / largest) * 100}%` }}
                      />
                    </span>
                  </button>
                </h3>
                <div
                  id={`fix-${index}`}
                  inert={!isOpen}
                  className={`grid transition-[grid-template-rows,opacity] duration-300 ease-out ${isOpen ? "grid-rows-[1fr]" : "grid-rows-[0fr] opacity-0"}`}
                >
                  <div className="overflow-hidden">
                    <p className="max-w-lg px-5 pt-1 leading-relaxed text-white/80 sm:px-7">{text}</p>
                    <dl className="flex gap-10 px-5 pb-6 pt-5 sm:px-7">
                      <div>
                        <dt className="text-sm text-white/70">Cost</dt>
                        <dd className="tabular mt-0.5 font-semibold">
                          {upgrade.estimated_cost_range.replace("-", " to ")}
                        </dd>
                      </div>
                      <div>
                        <dt className="text-sm text-white/70">Pays for itself in</dt>
                        <dd className="tabular mt-0.5 font-semibold">{formatPayback(upgrade.simple_payback_years)}</dd>
                      </div>
                    </dl>
                  </div>
                </div>
              </li>
            );
          })}
        </ul>
        <p className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 px-5 py-6 sm:px-7">
          <span className="text-white/80">All {fixes.length} together</span>
          <span className="figure text-3xl text-heat">
            {formatMoney(total.savings)} <span className="text-lg">/ yr</span>
          </span>
        </p>
      </div>
    </div>
  );
}
