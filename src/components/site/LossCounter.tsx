"use client";

import { useEffect, useRef } from "react";

const SECONDS_IN_YEAR = 365 * 24 * 60 * 60;

/** Counts the money that a building loses while the page is open. */
export function LossCounter({ yearlyLoss }: { yearlyLoss: number }) {
  const valueRef = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    const start = performance.now();
    const slow = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const timer = window.setInterval(
      () => {
        const seconds = (performance.now() - start) / 1000;
        if (valueRef.current) {
          valueRef.current.textContent = `$${((yearlyLoss / SECONDS_IN_YEAR) * seconds).toFixed(slow ? 2 : 3)}`;
        }
      },
      slow ? 5000 : 60,
    );
    return () => window.clearInterval(timer);
  }, [yearlyLoss]);

  return (
    <span ref={valueRef} aria-hidden className="tabular">
      $0.000
    </span>
  );
}
