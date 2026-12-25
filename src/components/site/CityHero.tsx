"use client";

import Link from "next/link";
import { useRef } from "react";

import { LossCounter } from "@/components/site/LossCounter";
import { ThermalCity } from "@/components/site/ThermalCity";
import { formatMoney } from "@/lib/format";

export function CityHero({ yearlySavings }: { yearlySavings: number }) {
  const sectionRef = useRef<HTMLElement>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);

  return (
    <section ref={sectionRef} className="group/city relative h-[230svh] bg-ink text-white">
      <div className="sticky top-0 h-svh min-h-[34rem] overflow-hidden">
        <ThermalCity sectionRef={sectionRef} headingRef={headingRef} />
        <div className="pointer-events-none absolute inset-x-0 bottom-0 h-3/5 bg-linear-to-t from-ink from-3% via-ink/60 to-transparent max-lg:h-[58%] max-lg:via-ink/75" />

        <h1
          ref={headingRef}
          className="city-heading absolute inset-x-0 top-[5.25rem] px-5 text-center group-data-ready/city:text-transparent"
        >
          <span className="block">
            <span data-word>Your</span> <span data-word>building</span>
          </span>{" "}
          <span className="block">
            <span data-word>leaks</span> <span data-word>money.</span>
          </span>
        </h1>

        <div data-intro className="city-intro absolute inset-x-0 bottom-0">
          <div className="mx-auto flex max-w-[80rem] flex-col gap-7 px-5 pb-8 sm:px-8 sm:pb-12 lg:flex-row lg:items-end lg:justify-between">
            <div>
              <p className="max-w-md text-lg leading-relaxed">
                Upload your utility bills. Architec shows where the energy goes, and which repairs pay back first.
              </p>
              <div className="mt-6 flex flex-wrap gap-3">
                <Link href="/audit" className="btn-primary">
                  Start an audit
                </Link>
                <Link href="/results?demo=1" className="btn-secondary">
                  See a sample audit
                </Link>
              </div>
            </div>
            <p className="max-w-xs leading-snug lg:text-right [@media(max-height:38rem)]:hidden">
              <span className="figure mb-2 block text-4xl text-heat lg:text-5xl">
                <LossCounter yearlyLoss={yearlySavings} />
              </span>
              lost by our sample building since you opened this page. That is {formatMoney(yearlySavings)} a year.
            </p>
          </div>
        </div>

        <div className="city-message absolute inset-x-0 bottom-0">
          <div className="mx-auto max-w-[80rem] px-5 pb-16 sm:px-8 lg:pb-24">
            <h2 className="display max-w-3xl">The same heat is in your bills.</h2>
            <p className="mt-5 max-w-lg text-lg leading-relaxed">
              You do not need a thermal camera. Architec compares twelve months of bills with the weather and with similar
              buildings.
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
