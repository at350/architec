"use client";

import Link from "next/link";
import { useRef } from "react";

import { AddressStart } from "@/components/site/AddressStart";
import { ThermalCity } from "@/components/site/ThermalCity";
import { formatMoney } from "@/lib/format";

/** Where each result is on the tower after the camera moves to it, and when it appears. */
const TAG_PLACES = [
  { after: 0.5, className: "left-[52%] top-[34%] sm:left-[56%]" },
  { after: 0.6, className: "right-[46%] top-[48%] sm:right-[54%] sm:top-[46%]" },
  { after: 0.7, className: "left-[48%] top-[62%] sm:left-[60%] sm:top-[60%]" },
];

type Props = {
  /** Savings for one year from the example audit. */
  results: Array<{ label: string; savings: number }>;
};

export function CityHero({ results }: Props) {
  const sectionRef = useRef<HTMLElement>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);

  return (
    <section ref={sectionRef} className="group/city relative h-[230svh] text-white">
      <div className="sticky top-0 h-svh min-h-[34rem] p-2 sm:p-3 [@media(max-height:26rem)]:min-h-0">
        <div className="relative h-full overflow-hidden rounded-[1.75rem] bg-ink">
          <ThermalCity sectionRef={sectionRef} headingRef={headingRef} />
          <div className="pointer-events-none absolute inset-x-0 bottom-0 h-2/5 bg-linear-to-t from-ink/95 via-ink/55 to-transparent" />

          <h1
            ref={headingRef}
            className="city-heading absolute inset-x-0 top-[5rem] text-center group-data-ready/city:text-transparent"
          >
            <span className="block">
              <span data-word>Cut</span> <span data-word>your</span>
            </span>{" "}
            <span className="block">
              <span data-word>utility</span> <span data-word>bills</span>
            </span>
          </h1>

          <div
            data-intro
            className="city-intro absolute inset-x-0 bottom-0 flex flex-col gap-5 p-4 sm:p-8 lg:flex-row lg:items-end lg:justify-between lg:p-10 [@media(max-height:26rem)]:p-4"
          >
            <p className="max-w-xs text-xl leading-snug [@media(max-height:26rem)]:hidden">
              A free energy audit, made from your utility bills.
            </p>
            <div className="flex w-full max-w-lg flex-col gap-3">
              <AddressStart />
              <Link href="/results?demo=1" className="text-link self-start px-2 lg:self-end">
                See an example
              </Link>
            </div>
          </div>

          <div className="pointer-events-none absolute inset-0" aria-hidden>
            {results.slice(0, TAG_PLACES.length).map(({ label, savings }, index) => (
              <div
                key={label}
                className={`city-tag absolute ${TAG_PLACES[index].className}`}
                style={{ "--after": TAG_PLACES[index].after } as React.CSSProperties}
              >
                <p className="rounded-2xl bg-white p-3.5 pr-5 text-ink shadow-[0_18px_50px_rgb(0_0_0/0.45)] sm:p-4 sm:pr-7">
                  <span className="block text-sm text-body">{label}</span>
                  <span className="figure tabular mt-1 block text-xl sm:text-2xl">
                    {formatMoney(savings)}
                    <span className="text-sm text-body"> / yr</span>
                  </span>
                </p>
              </div>
            ))}
          </div>

          <div className="city-message absolute inset-x-0 bottom-0 p-5 sm:p-8 lg:p-10">
            <h2 className="display max-w-3xl">See what’s wasting energy</h2>
          </div>
        </div>
      </div>
    </section>
  );
}
