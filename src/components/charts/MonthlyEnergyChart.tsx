"use client";

import { useState } from "react";

import type { MonthlyBreakdown } from "@/lib/analysis";
import { formatMoney, formatMonth } from "@/lib/format";

type Props = {
  months: MonthlyBreakdown[];
  /** The energy that the building uses each month in any weather, in kBtu. Null if it is not known. */
  baseload: number | null;
  /** "Fuels" for a building that uses fuel oil, propane or steam. */
  fuelName?: string;
};

const toMillion = (kbtu: number) => (kbtu / 1_000_000).toFixed(1);

/** A round axis limit with four equal steps. */
function axisTop(max: number) {
  const power = 10 ** Math.floor(Math.log10(Math.max(max, 1) / 4));
  const step = [1, 1.5, 2, 2.5, 3, 4, 5, 7.5, 10].find((candidate) => candidate * power * 4 >= max) ?? 10;
  return step * power * 4;
}

function axisLabel(kbtu: number) {
  if (kbtu >= 1_000_000) return `${Number((kbtu / 1_000_000).toFixed(2))}M`;
  if (kbtu >= 1_000) return `${Number((kbtu / 1_000).toFixed(1))}k`;
  return String(kbtu);
}

export function MonthlyEnergyChart({ months, baseload, fuelName = "Gas" }: Props) {
  const [active, setActive] = useState<number | null>(null);
  const top = axisTop(Math.max(...months.map((month) => month.totalKbtu), 0));
  const hasFlag = months.some((month) => month.isAnomaly);
  const useMillions = top >= 4_000_000;
  const amount = (kbtu: number) =>
    useMillions ? `${toMillion(kbtu)} million kBtu` : `${Math.round(kbtu).toLocaleString("en-US")} kBtu`;

  // Without the year, two bars can have the same name.
  const hasYears = new Set(months.map((month) => month.month.slice(0, 4))).size > 1;
  const isJanuary = (index: number) => months[index]?.month.endsWith("-01") ?? false;
  // The first year has no space if January follows immediately.
  const showsYear = (index: number) => hasYears && (isJanuary(index) || (index === 0 && !isJanuary(1) && !isJanuary(2)));

  const rows = months.map((month) => {
    const base = baseload === null ? month.totalKbtu : Math.min(month.totalKbtu, baseload);
    return { ...month, base, weather: Math.max(month.totalKbtu - base, 0) };
  });

  return (
    <figure>
      <figcaption className="flex flex-wrap items-center gap-x-6 gap-y-2 text-sm text-body">
        <Key color="var(--chart-base)" label={baseload === null ? "Energy use" : "Always on"} />
        {baseload !== null && <Key color="var(--chart-weather)" label="Changes with the season" />}
        {hasFlag && <Key color="var(--chart-flag)" label="Flagged month" />}
      </figcaption>

      <div className="mt-6 grid grid-cols-[2.75rem_minmax(0,1fr)]">
        <div className="tabular relative h-64 text-xs text-muted sm:h-80" aria-hidden>
          {[0, 0.25, 0.5, 0.75, 1].map((part) => (
            <span key={part} className="absolute left-0 translate-y-1/2" style={{ bottom: `${part * 100}%` }}>
              {axisLabel(top * part)}
            </span>
          ))}
        </div>

        <div className="relative h-64 sm:h-80">
          {[0.25, 0.5, 0.75, 1].map((part) => (
            <div key={part} className="absolute inset-x-0 h-px bg-line/70" style={{ bottom: `${part * 100}%` }} />
          ))}
          <div className="absolute inset-x-0 bottom-0 h-px bg-ink/60" />

          <div className="absolute inset-0 flex" onPointerLeave={() => setActive(null)}>
            {rows.map((row, index) => (
              <button
                key={row.month}
                type="button"
                className="group relative flex h-full min-w-0 flex-1 cursor-default flex-col items-center justify-end focus-visible:outline-offset-0"
                aria-label={`${formatMonth(row.month, true)}: ${amount(row.totalKbtu)}, ${formatMoney(row.cost)}${row.isAnomaly ? ", flagged" : ""}`}
                onPointerEnter={() => setActive(index)}
                onFocus={() => setActive(index)}
                onBlur={() => setActive(null)}
              >
                <span
                  data-bar
                  className={`flex w-[68%] max-w-11 flex-col gap-0.5 transition-opacity ${active !== null && active !== index ? "opacity-45" : ""}`}
                  style={{ height: `${(row.totalKbtu / top) * 100}%` }}
                >
                  {row.weather > top * 0.004 && (
                    <span
                      className="block min-h-0 rounded-t-[3px]"
                      style={{
                        flex: `${row.weather} 1 0`,
                        background: row.isAnomaly ? "var(--chart-flag)" : "var(--chart-weather)",
                      }}
                    />
                  )}
                  <span className="block min-h-0" style={{ flex: `${row.base} 1 0`, background: "var(--chart-base)" }} />
                </span>
              </button>
            ))}
          </div>

          {active !== null && rows[active] && (
            <div
              className="pointer-events-none absolute top-0 z-10 w-52 rounded-md bg-ink p-3 text-sm text-white"
              style={
                active < rows.length / 2
                  ? { left: `${((active + 1) / rows.length) * 100}%` }
                  : { right: `${((rows.length - active) / rows.length) * 100}%` }
              }
            >
              <p className="font-semibold">{formatMonth(rows[active].month, true)}</p>
              <p className="tabular mt-1">{amount(rows[active].totalKbtu)}</p>
              <p className="tabular text-white/75">{formatMoney(rows[active].cost)}</p>
              {rows[active].isAnomaly && <p className="mt-1 text-[#ff9a73]">Higher or lower than expected</p>}
            </div>
          )}
        </div>

        <div />
        <div className="mt-2 flex text-xs text-body" aria-hidden>
          {rows.map((row, index) => (
            <span key={row.month} className={`min-w-0 flex-1 text-center ${row.isAnomaly ? "font-semibold text-heat-text" : ""}`}>
              <span className="sm:hidden">{formatMonth(row.month).slice(0, 1)}</span>
              <span className="hidden sm:inline">{formatMonth(row.month)}</span>
              {showsYear(index) && (
                <span className="tabular mt-0.5 flex justify-center whitespace-nowrap font-normal text-muted">
                  {row.month.slice(0, 4)}
                </span>
              )}
            </span>
          ))}
        </div>
      </div>

      <details className="mt-5 text-sm print:hidden">
        <summary className="text-link w-fit cursor-pointer text-body">Show the numbers</summary>
        <div className="mt-3 overflow-x-auto">
          <table className="tabular w-full min-w-[30rem] text-left">
            <thead className="text-muted">
              <tr>
                <th className="py-2 font-medium">Month</th>
                <th className="py-2 text-right font-medium">Electricity (kBtu)</th>
                <th className="py-2 text-right font-medium">{fuelName} (kBtu)</th>
                <th className="py-2 text-right font-medium">Cost</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.month} className="border-t border-line">
                  <td className="py-2">
                    {formatMonth(row.month, true)}
                    {row.isAnomaly && <span className="ml-2 font-medium text-heat-text">Flagged</span>}
                  </td>
                  <td className="py-2 text-right">{Math.round(row.electricKbtu).toLocaleString("en-US")}</td>
                  <td className="py-2 text-right">{Math.round(row.gasKbtu).toLocaleString("en-US")}</td>
                  <td className="py-2 text-right">{formatMoney(row.cost)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </figure>
  );
}

function Key({ color, label }: { color: string; label: string }) {
  return (
    <span className="inline-flex items-center gap-2">
      <span className="h-3 w-3 rounded-[2px]" style={{ background: color }} aria-hidden />
      {label}
    </span>
  );
}
