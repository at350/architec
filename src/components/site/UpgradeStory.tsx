"use client";

import { useEffect, useRef, useState } from "react";

import { XrayBuilding, type BuildingSystem } from "@/components/site/XrayBuilding";
import type { ECMRecommendation } from "@/lib/audit-api";
import { formatMoney, formatPayback } from "@/lib/format";

/** Which building system goes with each upgrade in the sample audit. */
const STORY: Array<{ match: string; system: BuildingSystem; text: string }> = [
  {
    match: "retro-commissioning",
    system: "air",
    text: "Schedules and controls drift over the years, and equipment runs in empty rooms. Set them correctly again before you buy anything new.",
  },
  {
    match: "Cooling",
    system: "power",
    text: "Cooling makes the summer electricity peak. Run the cooling equipment and fans in a better sequence, with better temperature control.",
  },
  {
    match: "Heating",
    system: "heat",
    text: "Heating takes most of the energy. Repair the valves, and lower the water temperature when it is mild outside.",
  },
  {
    match: "Demand",
    system: "power",
    text: "When large machines start at the same time, the utility charges for that peak. Start them one after the other.",
  },
  {
    match: "Steam",
    system: "steam",
    text: "Heat escapes on its way to the rooms. Repair the steam traps, and put insulation on the pipes.",
  },
];

export function UpgradeStory({ recommendations }: { recommendations: ECMRecommendation[] }) {
  const [system, setSystem] = useState<BuildingSystem>("solid");
  const introRef = useRef<HTMLDivElement>(null);
  const itemsRef = useRef<Array<HTMLLIElement | null>>([]);

  const upgrades = STORY.flatMap((story) => {
    const upgrade = recommendations.find((item) => item.title.includes(story.match));
    return upgrade ? [{ ...story, upgrade }] : [];
  }).sort((a, b) => b.upgrade.estimated_savings_usd - a.upgrade.estimated_savings_usd);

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
          <h2 className="title max-w-md">{upgrades.length} upgrades that Architec found in one building</h2>
          <p className="mt-5 max-w-md text-lg leading-relaxed text-white/80">
            These are the results of the sample audit, with the largest savings first.
          </p>
        </div>

        <div className="max-lg:contents lg:col-start-2 lg:row-span-2 lg:row-start-1">
          <XrayBuilding
            system={system}
            className="sticky top-0 z-10 h-[46svh] bg-linear-to-b from-ink from-90% to-transparent lg:h-svh lg:bg-none"
          />
        </div>

        <div className="pb-20 pt-8 lg:pb-[24vh] lg:pt-[8vh]">
          <ol className="space-y-14 lg:space-y-[26vh]">
            {upgrades.map(({ system: itemSystem, text, upgrade }, index) => (
              <li
                key={upgrade.recommendation_id}
                ref={(element) => {
                  itemsRef.current[index] = element;
                }}
                data-system={itemSystem}
              >
                <p className="figure text-4xl text-heat sm:text-5xl">{formatMoney(upgrade.estimated_savings_usd)}</p>
                <p className="mt-2 text-white/70">
                  saved each year, paid back in {formatPayback(upgrade.simple_payback_years)}
                </p>
                <h3 className="heading mt-5">{upgrade.title}</h3>
                <p className="mt-2 max-w-md leading-relaxed text-white/80">{text}</p>
              </li>
            ))}
          </ol>
        </div>
      </div>
    </section>
  );
}
