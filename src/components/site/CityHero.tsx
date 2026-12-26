"use client";

import Link from "next/link";
import { useRef } from "react";

import { AddressStart } from "@/components/site/AddressStart";
import { ThermalCity } from "@/components/site/ThermalCity";

export function CityHero() {
  const sectionRef = useRef<HTMLElement>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);

  return (
    <section ref={sectionRef} className="group/city relative h-[230svh] bg-ink text-white">
      <div className="sticky top-0 h-svh min-h-[34rem] [@media(max-height:26rem)]:min-h-0 overflow-hidden">
        <ThermalCity sectionRef={sectionRef} headingRef={headingRef} />
        <div className="pointer-events-none absolute inset-x-0 bottom-0 h-3/5 bg-linear-to-t from-ink from-3% via-ink/60 to-transparent max-lg:h-[58%] max-lg:via-ink/75" />

        <h1
          ref={headingRef}
          className="city-heading absolute inset-x-0 top-[5.25rem] px-5 text-center group-data-ready/city:text-transparent"
        >
          <span className="block">
            <span data-word>Cut</span> <span data-word>your</span>
          </span>{" "}
          <span className="block">
            <span data-word>utility</span> <span data-word>bills</span>
          </span>
        </h1>

        <div data-intro className="city-intro absolute inset-x-0 bottom-0">
          <div className="mx-auto max-w-[80rem] px-5 pb-8 sm:px-8 sm:pb-12 [@media(max-height:26rem)]:pb-4">
            <p className="max-w-lg text-lg leading-relaxed [@media(max-height:38rem)]:text-base [@media(max-height:26rem)]:hidden">
              Architec is a free energy audit for commercial buildings. Upload a year of utility bills and get a list of
              fixes, with what each one costs and how much it saves.
            </p>
            <AddressStart className="mt-6" />
            <p className="mt-4 flex flex-wrap gap-x-5 gap-y-1">
              <Link href="/results?demo=1" className="text-link">
                See an example audit
              </Link>
              <span className="text-white/80 [@media(max-height:38rem)]:hidden">No account needed</span>
            </p>
          </div>
        </div>

        <div className="city-message absolute inset-x-0 bottom-0">
          <div className="mx-auto max-w-[80rem] px-5 pb-16 sm:px-8 lg:pb-24">
            <h2 className="display max-w-3xl">An energy audit without the site visit</h2>
            <p className="mt-5 max-w-lg text-lg leading-relaxed">
              Architec checks your bills against the local weather and buildings like yours, then points out where
              you’re paying for energy you don’t need.
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
