import type { Metadata } from "next";
import { Plus } from "lucide-react";
import Image from "next/image";
import Link from "next/link";

import { MonthlyEnergyChart } from "@/components/charts/MonthlyEnergyChart";
import { PeerComparison } from "@/components/charts/PeerComparison";
import { AddressStart } from "@/components/site/AddressStart";
import { CityHero } from "@/components/site/CityHero";
import { FixExplorer } from "@/components/site/FixExplorer";
import { StepPreview, type StepName } from "@/components/site/StepPreview";
import { formatMoney, formatMonth } from "@/lib/format";
import { SAMPLE_AUDIT } from "@/lib/sample-audit";

export const metadata: Metadata = { alternates: { canonical: "/" } };

const REPOSITORY_URL = "https://github.com/at350/architec";

const steps: Array<{ preview: StepName; title: string; text: string }> = [
  {
    preview: "address",
    title: "Enter the address",
    text: "We use it to pull local weather and find the right climate zone.",
  },
  {
    preview: "details",
    title: "Tell us about the building",
    text: "Size, age, opening hours, and how it’s heated and cooled. If you don’t know something, a rough guess is fine.",
  },
  {
    preview: "bills",
    title: "Upload your bills",
    text: "Electric, gas, oil, propane or steam. A full year works best, but you can start with fewer months.",
  },
  {
    preview: "results",
    title: "Get your results",
    text: "See what’s driving your costs, how you compare, and what to fix first. Save the report as a PDF to share with your team or a contractor.",
  },
];

const questions = [
  {
    question: "Does this replace an energy engineer?",
    answer:
      "No. Nobody visits your building, so treat the numbers as estimates. Architec helps you decide what’s worth looking into. Before you spend real money, get a quote or have an engineer take a look.",
  },
  {
    question: "What are you comparing my building to?",
    answer:
      "Real buildings of the same type, in a similar climate, from the U.S. Energy Information Administration’s 2018 survey of commercial buildings (CBECS).",
  },
  {
    question: "What kinds of buildings does it work for?",
    answer:
      "Commercial and institutional buildings in the U.S., including offices, schools, labs, stores, hospitals, warehouses and apartment buildings. It isn’t built for single-family homes.",
  },
  {
    question: "Is it really free?",
    answer: "Yes. Architec is an open-source project, and you can read all of the code on GitHub.",
  },
];

export default function Home() {
  const { analysis, peer, recommendations } = SAMPLE_AUDIT;
  const flaggedMonths = analysis.monthlyBreakdown.filter((month) => month.isAnomaly);
  const timesTypical = (analysis.siteEUI / peer.median_eui).toFixed(1);
  const yearlyCost = (analysis.totalCost / 1e6).toLocaleString("en-US", { maximumFractionDigits: 1 });
  const uses = [
    { label: "Heating", percent: analysis.heatingPercent, color: "var(--chart-weather)" },
    { label: "Always on", percent: analysis.baseloadPercent, color: "var(--chart-base)" },
    { label: "Cooling", percent: analysis.coolingPercent, color: "#a5cfe6" },
  ];

  return (
    <main>
      <CityHero />

      <section className="bg-ink text-white">
        <div className="mx-auto max-w-[80rem] px-5 pb-20 pt-24 sm:px-8 lg:pb-28 lg:pt-32">
          <div className="mb-10 grid items-end gap-x-16 gap-y-5 lg:mb-14 lg:grid-cols-2">
            <h2 className="title max-w-2xl">You get a list of fixes, biggest savings first</h2>
            <p className="max-w-lg text-lg leading-relaxed text-white/80">
              This one is from an example audit of an 800,000 sq ft university building that spends about ${yearlyCost}{" "}
              million a year on energy. Pick a fix to see what it covers.
            </p>
          </div>
          <FixExplorer recommendations={recommendations} />
        </div>
      </section>

      <section>
        <div className="mx-auto max-w-[80rem] px-5 py-20 sm:px-8 lg:py-28">
          <div className="grid items-end gap-x-16 gap-y-5 lg:grid-cols-2">
            <h2 className="title max-w-2xl">See where your energy money goes</h2>
            <p className="max-w-lg text-lg leading-relaxed text-body">
              The results page breaks your bills down by month and by use, and shows how you compare. These are the
              numbers for the example building.
            </p>
          </div>

          <div className="mt-10 grid gap-4 lg:mt-14 lg:grid-cols-6">
            <Card title="Energy use by month" className="grow-bars lg:col-span-4">
              <MonthlyEnergyChart months={analysis.monthlyBreakdown} baseload={analysis.estimatedBaseload} />
            </Card>

            <Card
              title={`${timesTypical}× a typical building`}
              text="Compared with similar buildings in a similar climate, per square foot."
              className="lg:col-span-2"
            >
              <PeerComparison siteEUI={analysis.siteEUI} median={peer.median_eui} topQuartile={peer.top_quartile_eui} />
            </Card>

            <Card
              title={`${Math.round(analysis.baseloadPercent)}% never turns off`}
              text="This part stays the same in every season. Some of it is normal. Some is equipment running when nobody is there."
              className="lg:col-span-2"
            >
              <div className="flex h-3 gap-0.5 overflow-hidden rounded-full" aria-hidden>
                {uses.map((use) => (
                  <span key={use.label} style={{ width: `${use.percent}%`, background: use.color }} />
                ))}
              </div>
              <dl className="mt-5 space-y-2.5">
                {uses.map((use) => (
                  <div key={use.label} className="flex items-center gap-2.5">
                    <span className="size-2.5 rounded-full" style={{ background: use.color }} aria-hidden />
                    <dt className="text-body">{use.label}</dt>
                    <dd className="tabular ml-auto font-semibold">{Math.round(use.percent)}%</dd>
                  </div>
                ))}
              </dl>
            </Card>

            <Card
              title={`${flaggedMonths.length} months look wrong`}
              text="The weather doesn’t explain these bills. It could be a broken control or a billing mistake."
              className="lg:col-span-2"
            >
              <ul className="divide-y divide-line border-y border-line">
                {flaggedMonths.map((month) => (
                  <li key={month.month} className="flex items-center gap-2.5 py-3.5">
                    <span className="size-2.5 rounded-full bg-[var(--chart-flag)]" aria-hidden />
                    {formatMonth(month.month, true)}
                    <span className="tabular ml-auto font-semibold">{formatMoney(month.cost)}</span>
                  </li>
                ))}
              </ul>
            </Card>

            <Card
              title="A report you can share"
              text="Save it as a PDF for your team or a contractor."
              className="group relative overflow-hidden lg:col-span-2"
            >
              <Image
                src="/landing/report.webp"
                alt="The first page of the example report"
                width={1200}
                height={900}
                sizes="(min-width: 1024px) 26rem, 90vw"
                className="-mb-8 rounded-t-lg border border-line transition-transform duration-300 group-hover:-translate-y-1.5"
              />
              <Link
                href="/report?demo=1"
                className="absolute inset-0 rounded-2xl focus-visible:-outline-offset-3"
                aria-label="Read the example report"
              />
            </Card>
          </div>
        </div>
      </section>

      <section id="how-it-works" className="bg-surface">
        <div className="mx-auto max-w-[80rem] px-5 py-20 sm:px-8 lg:py-28">
          <div className="grid items-end gap-x-16 gap-y-5 lg:grid-cols-2">
            <h2 className="title">How it works</h2>
            <p className="max-w-lg text-lg leading-relaxed text-body">
              You don’t need to know anything about energy. Just have last year’s bills handy.
            </p>
          </div>
          <ol className="mt-10 grid gap-x-4 gap-y-10 sm:grid-cols-2 lg:mt-14 lg:grid-cols-4">
            {steps.map((step, index) => (
              <li key={step.title}>
                <StepPreview name={step.preview} />
                <h3 className="mt-5 text-lg font-semibold">
                  {index + 1}. {step.title}
                </h3>
                <p className="mt-1.5 leading-relaxed text-body">{step.text}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section>
        <div className="mx-auto grid max-w-[80rem] gap-x-16 gap-y-8 px-5 py-20 sm:px-8 lg:grid-cols-[2fr_3fr] lg:py-28">
          <h2 className="title">Common questions</h2>
          <div className="divide-y divide-line border-y border-line">
            {questions.map((item) => (
              <details key={item.question} name="questions" className="smooth-details group">
                <summary className="flex cursor-pointer list-none items-center justify-between gap-6 py-5 text-lg font-semibold [&::-webkit-details-marker]:hidden">
                  {item.question}
                  <Plus
                    className="size-5 shrink-0 transition-transform duration-300 group-open:rotate-45"
                    aria-hidden
                  />
                </summary>
                <p className="max-w-2xl pb-6 leading-relaxed text-body">{item.answer}</p>
              </details>
            ))}
          </div>
        </div>
      </section>

      <section className="px-3 pb-3 sm:px-5 sm:pb-5">
        <div className="rounded-2xl bg-heat text-ink">
          <div className="mx-auto max-w-[80rem] px-5 py-20 text-center sm:px-8 lg:py-28">
            <h2 className="display">Run a free audit on your building</h2>
            <AddressStart className="mx-auto mt-9 text-left" dark />
          </div>
        </div>
      </section>

      <footer>
        <div className="mx-auto flex max-w-[80rem] flex-wrap justify-between gap-x-10 gap-y-4 px-5 py-10 text-body sm:px-8">
          <p>Architec. Free energy audits for commercial buildings.</p>
          <p className="flex gap-6">
            <Link href="/results?demo=1" className="text-link">
              Example audit
            </Link>
            <Link href="/method" className="text-link">
              Our method
            </Link>
            <a href={REPOSITORY_URL} className="text-link">
              GitHub
            </a>
          </p>
        </div>
      </footer>
    </main>
  );
}

type CardProps = { title: string; text?: string; className?: string; children: React.ReactNode };

/** One part of the results page. */
function Card({ title, text, className = "", children }: CardProps) {
  return (
    <div className={`flex min-w-0 flex-col rounded-2xl border border-line bg-surface p-5 sm:p-7 ${className}`}>
      <h3 className="heading">{title}</h3>
      {text && <p className="mt-1.5 leading-relaxed text-body">{text}</p>}
      <div className="mt-auto pt-7">{children}</div>
    </div>
  );
}
