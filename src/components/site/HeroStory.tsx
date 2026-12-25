"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { ContourBuilding, type BuildingFocus } from "@/components/site/ContourBuilding";
import type { ECMRecommendation } from "@/lib/audit-api";
import { formatMoney, formatPayback } from "@/lib/format";

/** Which part of the drawing goes with each upgrade in the sample audit. */
const STORY: Array<{ match: string; focus: BuildingFocus; text: string }> = [
  {
    match: "retro-commissioning",
    focus: "whole",
    text: "Schedules and controls drift over the years, and equipment runs in empty rooms. Set them correctly again before you buy anything new.",
  },
  {
    match: "Cooling",
    focus: "cooling",
    text: "Cooling makes the summer electricity peak. Run the cooling equipment and fans in a better sequence, with better temperature control.",
  },
  {
    match: "Heating",
    focus: "heating",
    text: "Heating takes 43% of the energy. Repair the valves, and lower the water temperature when it is mild outside.",
  },
  {
    match: "Demand",
    focus: "demand",
    text: "When large machines start at the same time, the utility charges for that peak. Start them one after the other.",
  },
];

export function HeroStory({ recommendations }: { recommendations: ECMRecommendation[] }) {
  const [focus, setFocus] = useState<BuildingFocus>("roof");
  const introRef = useRef<HTMLDivElement>(null);
  const itemsRef = useRef<Array<HTMLLIElement | null>>([]);

  const upgrades = STORY.flatMap((story) => {
    const upgrade = recommendations.find((item) => item.title.includes(story.match));
    return upgrade ? [{ ...story, upgrade }] : [];
  });

  // The upgrade at the middle of the screen controls the drawing.
  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        const entry = entries.find((item) => item.isIntersecting);
        const next = (entry?.target as HTMLElement | undefined)?.dataset.focus;
        if (next) setFocus(next as BuildingFocus);
      },
      { rootMargin: "-50% 0px -50% 0px" },
    );
    [introRef.current, ...itemsRef.current].forEach((element) => element && observer.observe(element));
    return () => observer.disconnect();
  }, []);

  return (
    <section className="bg-ink text-white">
      <div className="mx-auto grid max-w-[80rem] px-5 sm:px-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)]">
        <div
          ref={introRef}
          data-focus="roof"
          className="flex flex-col justify-center pb-6 pt-32 lg:min-h-svh lg:pb-24 lg:pt-28"
        >
          <h1 className="display">See where your building loses energy.</h1>
          <p className="mt-7 max-w-lg text-lg leading-relaxed text-white/80">
            Upload 12 months of utility bills. Architec compares your building with similar ones and ranks the upgrades
            that save the most money. It is free.
          </p>
          <div className="mt-9 flex flex-wrap gap-3">
            <Link href="/audit" className="btn-primary">
              Start an audit
            </Link>
            <Link href="/results?demo=1" className="btn-secondary">
              See a sample audit
            </Link>
          </div>
        </div>

        <div className="lg:col-start-2 lg:row-span-2 lg:row-start-1">
          <ContourBuilding
            focus={focus}
            className="block h-[25rem] [mask-image:linear-gradient(to_right,transparent,black_12%,black_88%,transparent)] w-full lg:sticky lg:top-0 lg:-mr-8 lg:h-svh lg:w-[calc(100%+2rem)]"
          />
        </div>

        <div className="pb-20 pt-8 lg:pb-[24vh] lg:pt-[8vh]">
          <h2 className="heading max-w-md text-white/80">Four upgrades from the sample audit</h2>
          <ol className="mt-10 space-y-14 lg:mt-[14vh] lg:space-y-[26vh]">
            {upgrades.map(({ focus: itemFocus, text, upgrade }, index) => (
              <li
                key={upgrade.recommendation_id}
                ref={(element) => {
                  itemsRef.current[index] = element;
                }}
                data-focus={itemFocus}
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
