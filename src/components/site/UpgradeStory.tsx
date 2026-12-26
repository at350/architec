"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { XrayBuilding, type BuildingSystem } from "@/components/site/XrayBuilding";
import type { ECMRecommendation } from "@/lib/audit-api";
import { formatMoney, formatPayback } from "@/lib/format";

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

type Props = {
  recommendations: ECMRecommendation[];
  /** The energy cost of the example building for one year. */
  yearlyCost: number;
};

export function UpgradeStory({ recommendations, yearlyCost }: Props) {
  const [system, setSystem] = useState<BuildingSystem>("solid");
  const introRef = useRef<HTMLDivElement>(null);
  const itemsRef = useRef<Array<HTMLLIElement | null>>([]);

  const upgrades = STORY.flatMap((story) => {
    const upgrade = recommendations.find((item) => item.title.includes(story.match));
    return upgrade ? [{ ...story, upgrade }] : [];
  }).sort((a, b) => b.upgrade.estimated_savings_usd - a.upgrade.estimated_savings_usd);

  const millions = (yearlyCost / 1e6).toLocaleString("en-US", { maximumFractionDigits: 1 });

  // The upgrade a little below the middle of the screen controls the picture.
  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        const entry = entries.find((item) => item.isIntersecting);
        const next = (entry?.target as HTMLElement | undefined)?.dataset.system;
        if (next) setSystem(next as BuildingSystem);
      },
      { rootMargin: "-60% 0px -40% 0px" },
    );
    [introRef.current, ...itemsRef.current].forEach((element) => element && observer.observe(element));
    return () => observer.disconnect();
  }, []);

  return (
    <section className="relative -mt-px bg-ink text-white">
      <div className="mx-auto max-w-[80rem] px-5 sm:px-8 lg:grid lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)]">
        <div
          ref={introRef}
          data-system="solid"
          className="flex flex-col justify-center pb-6 pt-24 lg:min-h-[80svh] lg:pb-24 lg:pt-28"
        >
          <h2 className="title max-w-md">You get a list of fixes, biggest savings first</h2>
          <p className="mt-5 max-w-md text-lg leading-relaxed text-white/80">
            Here is the list from an example audit of an 800,000 sq ft university building that spends about ${millions}{" "}
            million a year on energy. The orange parts show what each fix covers.
          </p>
          <p className="mt-5">
            <Link href="/results?demo=1" className="text-link">
              See the full example
            </Link>
          </p>
        </div>

        <div className="max-lg:contents lg:col-start-2 lg:row-span-2 lg:row-start-1">
          <XrayBuilding
            system={system}
            className="sticky top-0 z-10 h-[46svh] bg-ink max-lg:mask-b-from-90% lg:h-svh"
          />
        </div>

        <div className="pb-20 pt-8 lg:pb-[24vh] lg:pt-[8vh]">
          <ol className="space-y-14 lg:space-y-[26vh]">
            {upgrades.map(({ system: itemSystem, title, text, upgrade }, index) => (
              <li
                key={upgrade.recommendation_id}
                ref={(element) => {
                  itemsRef.current[index] = element;
                }}
                data-system={itemSystem}
              >
                <p className="figure text-4xl text-heat sm:text-5xl">
                  {formatMoney(upgrade.estimated_savings_usd)}
                  <span className="text-[0.5em]"> a year saved</span>
                </p>
                <h3 className="heading mt-4">{title}</h3>
                <p className="mt-2 max-w-md leading-relaxed text-white/80">{text}</p>
                <p className="mt-3 text-white/80">
                  Costs {upgrade.estimated_cost_range.replace("-", " to ")}. Pays for itself in about{" "}
                  {formatPayback(upgrade.simple_payback_years)}.
                </p>
              </li>
            ))}
          </ol>
        </div>
      </div>
    </section>
  );
}
