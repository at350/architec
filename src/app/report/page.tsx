"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceDot,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { AuditManagerWidget } from "@/components/report/AuditManagerWidget";
import { ReportMarkdown } from "@/components/report/ReportMarkdown";
import { SampleNotice } from "@/components/ui/SampleNotice";
import { SavedAuditGate } from "@/components/ui/SavedAuditGate";
import { useAudit } from "@/context/AuditContext";
import { formatMoney, formatMonth, formatOrdinal, formatPayback } from "@/lib/format";
import { rebateLink } from "@/lib/rebates";
import { SAMPLE_AUDIT } from "@/lib/sample-audit";

const MODEL_YEARS = 10;

const SECTIONS = [
  { id: "summary", label: "Summary" },
  { id: "details", label: "Details" },
  { id: "upgrades", label: "Upgrades" },
  { id: "money", label: "Costs and savings" },
  { id: "next", label: "Next steps" },
];

export default function ReportPage() {
  return (
    <Suspense fallback={null}>
      <Report />
    </Suspense>
  );
}

function Report() {
  if (useSearchParams().get("demo") === "1") {
    return <ReportDocument isDemo />;
  }
  return (
    <SavedAuditGate>
      <ReportDocument isDemo={false} />
    </SavedAuditGate>
  );
}

function ReportDocument({ isDemo }: { isDemo: boolean }) {
  const audit = useAudit();

  const analysis = isDemo ? SAMPLE_AUDIT.analysis : audit.analysisResults;
  const address = (isDemo ? SAMPLE_AUDIT.building.address : audit.buildingInfo.address) || "This building";
  const rebates = rebateLink(address);
  const markdown = (isDemo ? SAMPLE_AUDIT.report?.markdown : audit.reportMarkdown) ?? "";
  const anomalies = isDemo ? SAMPLE_AUDIT.anomalies : audit.anomalies;
  const warnings = isDemo ? SAMPLE_AUDIT.warnings : audit.auditWarnings;
  const upgrades = [...(isDemo ? SAMPLE_AUDIT.recommendations : audit.recommendations)].sort(
    (a, b) => b.estimated_savings_usd - a.estimated_savings_usd,
  );

  const annualSavings = upgrades.reduce((sum, upgrade) => sum + upgrade.estimated_savings_usd, 0);
  const upfrontCost = upgrades.reduce((sum, upgrade) => {
    const cost = middleOfRange(upgrade.estimated_cost_range);
    return sum + (cost || (upgrade.simple_payback_years ?? 0) * upgrade.estimated_savings_usd);
  }, 0);
  const breakEven = annualSavings > 0 ? upfrontCost / annualSavings : null;
  const flaggedMonths = anomalies.filter((item) => item.flagged).map((item) => formatMonth(item.month, true));
  const fastest = [...upgrades]
    .filter((upgrade) => upgrade.simple_payback_years !== null)
    .sort((a, b) => a.simple_payback_years! - b.simple_payback_years!)[0];

  return (
    <main className="mx-auto max-w-[80rem] px-5 pb-24 pt-10 sm:px-8 lg:pt-14 print:max-w-none print:p-0">
      {isDemo && <SampleNotice />}

      <div className="flex flex-wrap items-end justify-between gap-6">
        <div>
          <h1 className="title">Energy audit report</h1>
          <p className="mt-3 text-lg text-body">{address}</p>
        </div>
        <div className="flex flex-wrap gap-3 print:hidden">
          <Link href={isDemo ? "/results?demo=1" : "/results"} className="btn-secondary">
            Back to the results
          </Link>
          <button type="button" onClick={() => window.print()} className="btn-primary">
            Print or save as PDF
          </button>
        </div>
      </div>

      <div className="mt-12 grid items-start gap-x-16 gap-y-8 lg:grid-cols-[12rem_minmax(0,1fr)] print:mt-8 print:block">
        <aside className="lg:sticky lg:top-8 print:hidden">
          <nav aria-label="Report contents">
            <ol className="flex flex-wrap gap-x-6 lg:flex-col">
              {SECTIONS.map((section) => (
                <li key={section.id}>
                  <a href={`#${section.id}`} className="block py-2 underline-offset-4 hover:underline">
                    {section.label}
                  </a>
                </li>
              ))}
            </ol>
          </nav>
          <AuditManagerWidget
            reportMarkdown={markdown}
            buildingAddress={address}
            sessionKey={isDemo ? "demo" : (audit.auditId ?? "no-audit-id")}
          />
        </aside>

        <div className="panel min-w-0 space-y-14 p-5 sm:p-10 print:space-y-10 print:p-0">
          <section id="summary" aria-labelledby="summary-title">
            <h2 id="summary-title" className="heading">
              Summary
            </h2>
            {analysis && (
              <p className="mt-4 max-w-[46rem] text-lg leading-relaxed">
                The building uses {analysis.siteEUI.toFixed(1)} kBtu of energy for each square foot in a year. The energy
                costs {formatMoney(analysis.totalCost)} a year. It is in the{" "}
                {formatOrdinal(Math.min(99, Math.max(1, analysis.peerPercentile ?? 50)))} percentile of similar buildings for efficiency, where 100th
                is best.
              </p>
            )}
            <dl className="mt-8 grid gap-x-8 gap-y-6 sm:grid-cols-3">
              <Fact label="Savings each year from all upgrades" value={formatMoney(annualSavings)} />
              <Fact label="Time to pay back all upgrades" value={formatPayback(breakEven)} />
              <Fact label="Largest savings" value={upgrades[0]?.title ?? "No upgrade found"} />
            </dl>
            {flaggedMonths.length > 0 && (
              <p className="mt-8 rounded-md bg-heat-soft px-5 py-4">
                <strong className="font-semibold text-heat-text">Look at {flaggedMonths.join(", ")}.</strong> The weather
                does not explain the energy use.
              </p>
            )}
            {warnings.length > 0 && (
              <div className="mt-4 rounded-md bg-heat-soft px-5 py-4">
                <p className="font-semibold text-heat-text">Check these before you use the report</p>
                <ul className="mt-1 list-disc pl-5">
                  {warnings.map((warning) => (
                    <li key={warning}>{warning}</li>
                  ))}
                </ul>
              </div>
            )}
          </section>

          <section id="details" aria-labelledby="details-title">
            <h2 id="details-title" className="heading">
              Details
            </h2>
            {markdown ? <ReportMarkdown markdown={markdown} /> : <p className="mt-4 text-body">There is no written report.</p>}
          </section>

          <section id="upgrades" aria-labelledby="upgrades-title">
            <h2 id="upgrades-title" className="heading">
              Upgrades
            </h2>
            {upgrades.length > 0 ? (
              <div className="mt-4 overflow-x-auto" tabIndex={0} role="region" aria-labelledby="upgrades-title">
                <table className="tabular w-full min-w-[44rem] text-left print:min-w-0 print:text-sm">
                  <thead>
                    <tr className="border-b border-ink align-bottom text-sm">
                      <th className="py-3 pr-5 font-semibold">Upgrade</th>
                      <th className="py-3 pr-5 font-semibold">Cost</th>
                      <th className="py-3 pr-5 text-right font-semibold">Savings a year</th>
                      <th className="py-3 pr-5 font-semibold">Pays back in</th>
                      <th className="py-3 pr-5 text-right font-semibold">Net value, 10 years</th>
                      <th className="py-3 font-semibold">Difficulty</th>
                    </tr>
                  </thead>
                  <tbody>
                    {upgrades.map((upgrade) => (
                      <tr key={upgrade.recommendation_id} className="border-b border-line align-top">
                        <th scope="row" className="py-4 pr-5 font-semibold">
                          {upgrade.title}
                        </th>
                        <td className="py-4 pr-5">{upgrade.estimated_cost_range.replace("-", " to ")}</td>
                        <td className="py-4 pr-5 text-right">{formatMoney(upgrade.estimated_savings_usd)}</td>
                        <td className="whitespace-nowrap py-4 pr-5">{formatPayback(upgrade.simple_payback_years)}</td>
                        <td className="py-4 pr-5 text-right">{formatMoney(upgrade.npv_10y)}</td>
                        <td className="py-4">{upgrade.implementation_complexity}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="mt-4 text-body">The audit found no upgrades for this building.</p>
            )}
          </section>

          <section id="money" aria-labelledby="money-title" className="avoid-break">
            <h2 id="money-title" className="heading">
              Costs and savings
            </h2>
            {breakEven !== null ? (
              <>
                <p className="mt-4 max-w-[46rem] leading-relaxed text-body">
                  All upgrades together cost about {formatMoney(upfrontCost)}, the middle of the estimates.{" "}
                  {breakEven <= MODEL_YEARS
                    ? `The savings pay for them in ${formatPayback(breakEven)}. After ${MODEL_YEARS} years, you are ${formatMoney(annualSavings * MODEL_YEARS - upfrontCost)} ahead.`
                    : `The savings do not pay for them in ${MODEL_YEARS} years.`}{" "}
                  Energy prices stay the same in this estimate.
                </p>
                <SavingsChart upfrontCost={upfrontCost} annualSavings={annualSavings} breakEven={breakEven} />
              </>
            ) : (
              <p className="mt-4 text-body">There are no savings to show.</p>
            )}
          </section>

          <section id="next" aria-labelledby="next-title" className="avoid-break">
            <h2 id="next-title" className="heading">
              Next steps
            </h2>
            <ol className="mt-4 max-w-[46rem] list-decimal space-y-3 pl-5 leading-relaxed">
              {flaggedMonths.length > 0 && (
                <li>Find out what was different in {flaggedMonths.join(", ")}. Check the meter readings first.</li>
              )}
              {fastest && (
                <li>
                  Get a contractor price for the upgrade that pays back first: {fastest.title.toLowerCase()} (
                  {formatPayback(fastest.simple_payback_years).toLowerCase()}).
                </li>
              )}
              <li>
                Ask your utility company about rebates before you sign a contract.
                {rebates && (
                  <>
                    {" "}
                    Also examine the{" "}
                    <a href={rebates.url} target="_blank" rel="noreferrer" className="text-link">
                      list of rebates and incentives for {rebates.state}
                    </a>{" "}
                    in the DSIRE database.
                  </>
                )}
              </li>
              <li>Have an engineer check the building before you spend a large amount. These numbers are estimates.</li>
            </ol>
          </section>
        </div>
      </div>
    </main>
  );
}

function SavingsChart({
  upfrontCost,
  annualSavings,
  breakEven,
}: {
  upfrontCost: number;
  annualSavings: number;
  breakEven: number;
}) {
  const data = Array.from({ length: MODEL_YEARS + 1 }, (_, year) => ({
    year,
    total: annualSavings * year - upfrontCost,
  }));
  const axis = { tickLine: false, axisLine: false, tick: { fontSize: 13, fill: "var(--text-muted)" } };

  return (
    <figure className="mt-6">
      <figcaption className="mb-3 text-sm text-body">Total savings minus the cost, by year</figcaption>
      <div className="h-72 min-w-0">
        <ResponsiveContainer width="100%" height="100%" minWidth={1} minHeight={1}>
          <LineChart data={data} margin={{ top: 24, right: 12, bottom: 0, left: 0 }} accessibilityLayer>
            <CartesianGrid vertical={false} stroke="var(--line)" />
            <XAxis dataKey="year" type="number" domain={[0, MODEL_YEARS]} tickCount={6} {...axis} />
            <YAxis width={64} tickFormatter={compactMoney} {...axis} />
            <Tooltip
              formatter={(value) => [formatMoney(Number(value)), "Total"]}
              labelFormatter={(year) => `Year ${year}`}
              contentStyle={{ borderRadius: 6, border: "1px solid var(--line)", color: "var(--ink)" }}
              itemStyle={{ color: "var(--ink)" }}
            />
            <ReferenceLine y={0} stroke="var(--ink)" />
            <Line
              type="linear"
              dataKey="total"
              stroke="var(--chart-base)"
              strokeWidth={2}
              dot={false}
              isAnimationActive={false}
            />
            {breakEven <= MODEL_YEARS && (
              <ReferenceDot
                x={breakEven}
                y={0}
                r={5}
                fill="var(--chart-base)"
                stroke="var(--surface)"
                strokeWidth={2}
                label={{ value: "Paid back", position: "bottom", offset: 10, dx: 36, fontSize: 13, fill: "var(--ink)" }}
              />
            )}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </figure>
  );
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col-reverse justify-end">
      <dt className="mt-1.5 text-body">{label}</dt>
      <dd className="text-2xl font-semibold leading-tight">{value}</dd>
    </div>
  );
}

function compactMoney(value: number) {
  const sign = value < 0 ? "-" : "";
  const amount = Math.abs(value);
  if (amount >= 1_000_000) {
    return `${sign}$${Number((amount / 1_000_000).toFixed(1))}M`;
  }
  return amount >= 1_000 ? `${sign}$${Math.round(amount / 1_000)}k` : `${sign}$${Math.round(amount)}`;
}

/** The middle of a range such as "$8,000-$12,000", or 0 when the text has no number. */
function middleOfRange(range: string) {
  const numbers = Array.from(range.matchAll(/\d[\d,]*/g)).map((match) => Number(match[0].replaceAll(",", "")));
  return numbers.length === 0 ? 0 : (numbers[0] + (numbers[1] ?? numbers[0])) / 2;
}
