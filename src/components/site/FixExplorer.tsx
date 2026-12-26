"use client";

import { useEffect, useRef, useState } from "react";

import { XrayBuilding } from "@/components/site/XrayBuilding";
import type { ExampleFix } from "@/lib/example-fixes";
import { formatMoney, formatPayback } from "@/lib/format";

/** The fixes from the example audit. The visitor selects one, and the building shows the parts that it covers. */
export function FixExplorer({ fixes }: { fixes: ExampleFix[] }) {
  const [openIndex, setOpenIndex] = useState(0);
  const [isSeen, setIsSeen] = useState(false);
  const panelRef = useRef<HTMLDivElement>(null);

  // The walls become clear when the visitor gets here, and not before.
  useEffect(() => {
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setIsSeen(true);
          observer.disconnect();
        }
      },
      { rootMargin: "0px 0px -40% 0px" },
    );
    if (panelRef.current) observer.observe(panelRef.current);
    return () => observer.disconnect();
  }, []);

  return (
    <div ref={panelRef} className="relative flex flex-1 flex-col sm:min-h-[29rem] sm:flex-row sm:items-end">
      <XrayBuilding
        system={isSeen ? (fixes[openIndex]?.system ?? "solid") : "solid"}
        className="relative -mt-10 h-80 sm:absolute sm:-bottom-10 sm:-top-28 sm:left-[36%] sm:right-0 sm:mt-0 sm:h-auto"
      />
      <ul className="relative w-full space-y-1.5 sm:w-[22rem]">
        {fixes.map(({ label, savings, costRange, paybackYears }, index) => {
          const isOpen = index === openIndex;
          return (
            <li
              key={label}
              className={`rounded-2xl transition-colors duration-300 ${isOpen ? "bg-white text-ink" : "bg-white/7 text-white hover:bg-white/12"}`}
            >
              <h4>
                <button
                  type="button"
                  aria-expanded={isOpen}
                  aria-controls={`fix-${index}`}
                  onClick={() => setOpenIndex(index)}
                  className="flex w-full cursor-pointer items-baseline justify-between gap-4 rounded-2xl px-5 py-4 text-left"
                >
                  <span className="font-medium">{label}</span>
                  <span className="tabular whitespace-nowrap">{formatMoney(savings)} / yr</span>
                </button>
              </h4>
              <div
                id={`fix-${index}`}
                inert={!isOpen}
                className={`grid transition-[grid-template-rows,opacity] duration-300 ease-out ${isOpen ? "grid-rows-[1fr]" : "grid-rows-[0fr] opacity-0"}`}
              >
                <dl className="flex gap-x-8 overflow-hidden px-5 max-[360px]:gap-x-4">
                  <div className="pb-5">
                    <dt className="text-sm text-body">Costs</dt>
                    <dd className="tabular font-medium">{costRange}</dd>
                  </div>
                  <div className="pb-5">
                    <dt className="text-sm text-body">Pays back in</dt>
                    <dd className="tabular font-medium">{formatPayback(paybackYears)}</dd>
                  </div>
                </dl>
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
