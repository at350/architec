"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";

import { MonthlyEnergyChart } from "@/components/charts/MonthlyEnergyChart";
import { PeerComparison } from "@/components/charts/PeerComparison";
import { DeleteAudit } from "@/components/ui/DeleteAudit";
import { SampleNotice } from "@/components/ui/SampleNotice";
import { SavedAuditGate } from "@/components/ui/SavedAuditGate";
import { useAudit } from "@/context/AuditContext";
import type { MonthlyBreakdown } from "@/lib/analysis";
import { describeSourceEnergy, describeWeatherFit, formatEmissions, formatMoney, formatMonth, formatOrdinal, formatPayback } from "@/lib/format";
import { monthlyCsv } from "@/lib/monthly-csv";
import { SAMPLE_AUDIT } from "@/lib/sample-audit";

export default function ResultsPage() {
  return (
    <Suspense fallback={null}>
      <Results />
    </Suspense>
  );
}

function Results() {
  if (useSearchParams().get("demo") === "1") {
    return <ResultsDashboard isDemo />;
  }
  return (
    <SavedAuditGate>
      <ResultsDashboard isDemo={false} />
    </SavedAuditGate>
  );
}

function ResultsDashboard({ isDemo }: { isDemo: boolean }) {
  const audit = useAudit();

  const analysis = isDemo ? SAMPLE_AUDIT.analysis : audit.analysisResults;
  const building = isDemo ? SAMPLE_AUDIT.building : audit.buildingInfo;
  const peer = isDemo ? SAMPLE_AUDIT.peer : audit.peerInsights;
  const findings = isDemo ? SAMPLE_AUDIT.diagnostics : audit.diagnosticHypotheses;
  const warnings = isDemo ? SAMPLE_AUDIT.warnings : audit.auditWarnings;
  const upgrades = [...(isDemo ? SAMPLE_AUDIT.recommendations : audit.recommendations)].sort(
    (a, b) => b.estimated_savings_usd - a.estimated_savings_usd,
  );

  if (!analysis) {
    return null;
  }

  // Higher percentile = more efficient than more peers.
  const percentile = Math.min(99, Math.max(1, Math.round(peer?.percentile ?? analysis.peerPercentile ?? 50)));
  const totalSavings = upgrades.reduce((sum, item) => sum + item.estimated_savings_usd, 0);
  // Ten times a typical building, or a tenth of it, is almost always a wrong floor area or a missing bill.
  const ratio = peer?.median_eui ? analysis.siteEUI / peer.median_eui : 1;
  const notes =
    ratio > 10 || (ratio > 0 && ratio < 0.1)
      ? ["The energy use for each square foot is not usual. Check the floor area and the bills.", ...warnings]
      : warnings;
  const flaggedMonths = analysis.monthlyBreakdown.filter((month) => month.isAnomaly);
  const emissions = formatEmissions(
    analysis.electricityEmissionsTons,
    analysis.gasEmissionsTons,
    analysis.fuelMix ? "fuels" : "gas",
  );
  const fuelName = analysis.fuelMix ? "Fuels" : "Gas";
  const sourceEnergy = describeSourceEnergy(peer?.source_eui, peer?.source_median_eui);
  const reportHref = isDemo ? "/report?demo=1" : "/report";

  return (
    <main className="mx-auto max-w-[80rem] px-5 pb-24 pt-10 sm:px-8 lg:pt-14">
      {isDemo && <SampleNotice />}

      <p className="text-body">{building.address}</p>
      <h1 className="title mt-3 max-w-4xl">{headline(analysis.siteEUI, peer?.median_eui)}</h1>

      <div className="mt-8 flex flex-wrap gap-3">
        <Link href={reportHref} className="btn-primary">
          Open the full report
        </Link>
        {!isDemo && (
          <Link href="/results/3d" className="btn-secondary">
            Open the 3D view
          </Link>
        )}
      </div>

      <dl className="mt-12 grid gap-x-10 gap-y-8 sm:grid-cols-3">
        <Stat label="Energy cost for one year" value={formatMoney(analysis.totalCost)} />
        <Stat
          label={upgrades.length === 1 ? "Savings each year from 1 upgrade" : `Savings each year from ${upgrades.length} upgrades`}
          value={formatMoney(totalSavings)}
        />
        <Stat label="Efficiency rank, where 100th is best" value={formatOrdinal(percentile)} detail="percentile" />
      </dl>
      {emissions && <p className="mt-8 text-body">{emissions}</p>}

      {notes.length > 0 && (
        <section className="mt-10 rounded-lg bg-heat-soft p-5 sm:p-6" aria-labelledby="warnings">
          <h2 id="warnings" className="font-semibold text-heat-text">
            Check these before you use the results
          </h2>
          <ul className="mt-2 list-disc space-y-1 pl-5 leading-relaxed">
            {notes.map((warning) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        </section>
      )}

      <div className="mt-12 grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_24rem]">
        <section className="panel p-5 sm:p-7" aria-labelledby="monthly">
          <h2 id="monthly" className="heading">
            Energy use by month
          </h2>
          <p className="mb-5 mt-1 text-body">
            {describeWeatherFit(analysis.prism?.cv_rmse, flaggedMonths.map((month) => month.month))}
          </p>
          <MonthlyEnergyChart
            months={analysis.monthlyBreakdown}
            baseload={analysis.estimatedBaseload}
            fuelName={fuelName}
          />
          <div className="mt-5 flex flex-wrap gap-x-8">
            {!isDemo && (
              <Link href="/results/numbers" className="text-link py-2">
                Correct the numbers from your bills
              </Link>
            )}
            <button
              type="button"
              onClick={() => downloadCsv(analysis.monthlyBreakdown, fuelName)}
              className="text-link py-2"
            >
              Download the monthly numbers (CSV)
            </button>
          </div>
        </section>

        <section className="panel p-5 sm:p-7" aria-labelledby="peers">
          <h2 id="peers" className="heading">
            Compared with similar buildings
          </h2>
          {peer ? (
            <>
              <p className="mb-6 mt-1 text-body">
                {peer.archetype_label}. Climate zone {peer.climate_zone}.
              </p>
              <PeerComparison siteEUI={analysis.siteEUI} median={peer.median_eui} topQuartile={peer.top_quartile_eui} />
              {sourceEnergy && <p className="mt-4 text-body">{sourceEnergy}</p>}
            </>
          ) : (
            <p className="mt-1 text-body">There is no comparison data for this building.</p>
          )}
        </section>
      </div>

      <section className="panel mt-5 p-5 sm:p-7" aria-labelledby="upgrades">
        <h2 id="upgrades" className="heading">
          Upgrades, largest savings first
        </h2>
        {upgrades.length > 0 ? (
          <ol className="mt-6 space-y-8">
            {upgrades.map((upgrade) => (
              <li
                key={upgrade.recommendation_id}
                className="grid gap-x-8 gap-y-3 md:grid-cols-[minmax(0,1fr)_18rem]"
              >
                <div>
                  <h3 className="text-lg font-semibold">{upgrade.title}</h3>
                  <p className="mt-1 max-w-2xl leading-relaxed text-body">{upgrade.description}</p>
                </div>
                <div>
                  <p className="tabular text-lg font-semibold">
                    {formatMoney(upgrade.estimated_savings_usd)} <span className="font-normal text-body">a year</span>
                  </p>
                  <div
                    className="mt-1.5 h-2 rounded-r-[3px] bg-[var(--chart-base)]"
                    style={{ width: `${(upgrade.estimated_savings_usd / Math.max(upgrades[0].estimated_savings_usd, 1)) * 100}%` }}
                    aria-hidden
                  />
                  <p className="mt-2 text-sm text-body">
                    Pays back in {formatPayback(upgrade.simple_payback_years).toLowerCase()}. Costs{" "}
                    {upgrade.estimated_cost_range.replace("-", " to ")}.
                  </p>
                </div>
              </li>
            ))}
          </ol>
        ) : (
          <p className="mt-2 text-body">The audit found no upgrades for this building.</p>
        )}
      </section>

      <section className="mt-16" aria-labelledby="findings">
        <h2 id="findings" className="title">
          Why the energy use is what it is
        </h2>
        {findings.length > 0 ? (
          <ul className="mt-8 grid gap-x-12 gap-y-9 md:grid-cols-2">
            {findings.map((finding) => (
              <li key={finding.hypothesis_id}>
                <h3 className="text-lg font-semibold">{finding.title}</h3>
                <p className="mt-2 leading-relaxed text-body">{finding.description}</p>
                <p className="mt-2 text-sm text-muted">
                  Confidence {finding.confidence} of 5
                  {finding.evidence_months.length > 0 &&
                    `. Seen in ${[...new Set(finding.evidence_months)].map((month) => formatMonth(month, true)).join(" and ")}`}
                </p>
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-4 text-body">The audit found no clear cause.</p>
        )}
      </section>

      <p className="mt-16">
        <Link href="/method" className="text-link">
          How the audit calculates these numbers
        </Link>
      </p>

      {!isDemo && audit.auditId && <DeleteAudit auditId={audit.auditId} />}
    </main>
  );
}

function downloadCsv(months: MonthlyBreakdown[], fuelName: string) {
  const url = URL.createObjectURL(new Blob([monthlyCsv(months, fuelName)], { type: "text/csv" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = "architec-monthly-energy.csv";
  link.click();
  URL.revokeObjectURL(url);
}

function headline(siteEUI: number, median: number | undefined) {
  if (!median || !siteEUI) {
    return "Your audit results";
  }
  const ratio = siteEUI / median;
  if (ratio >= 1.5) {
    return `This building uses ${ratio.toFixed(1)} times the energy of a typical similar building.`;
  }
  const difference = Math.round(Math.abs(ratio - 1) * 100);
  if (difference < 5) {
    return "This building uses about the same energy as a typical similar building.";
  }
  return `This building uses ${difference}% ${ratio > 1 ? "more" : "less"} energy than a typical similar building.`;
}

function Stat({ label, value, detail }: { label: string; value: string; detail?: string }) {
  return (
    <div className="flex flex-col-reverse justify-end">
      <dt className="mt-2 text-body">{label}</dt>
      <dd className="figure text-4xl lg:text-5xl">
        {value}
        {detail && <span className="ml-2 text-lg font-medium text-body">{detail}</span>}
      </dd>
    </div>
  );
}
