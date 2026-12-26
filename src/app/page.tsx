import type { Metadata } from "next";
import Link from "next/link";

import { MonthlyEnergyChart } from "@/components/charts/MonthlyEnergyChart";
import { PeerComparison } from "@/components/charts/PeerComparison";
import { CityHero } from "@/components/site/CityHero";
import { UpgradeStory } from "@/components/site/UpgradeStory";
import { formatMoney, formatMonth } from "@/lib/format";
import { SAMPLE_AUDIT } from "@/lib/sample-audit";

export const metadata: Metadata = { alternates: { canonical: "/" } };

const REPOSITORY_URL = "https://github.com/at350/architec";

const steps = [
  {
    title: "Enter the address",
    text: "We use it to pull local weather and find the right climate zone.",
  },
  {
    title: "Tell us about the building",
    text: "Size, age, opening hours, and how it’s heated and cooled. If you don’t know something, a rough guess is fine.",
  },
  {
    title: "Upload your bills",
    text: "Electric, gas, oil, propane or steam. A full year works best, but you can start with fewer months.",
  },
  {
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

  return (
    <main>
      <CityHero />
      <UpgradeStory recommendations={recommendations} yearlyCost={analysis.totalCost} />

      <section className="bg-surface">
        <div className="mx-auto max-w-[80rem] px-5 py-20 sm:px-8 lg:py-28">
          <h2 className="title max-w-3xl">See what’s behind each bill</h2>
          <p className="mt-6 max-w-2xl text-lg leading-relaxed text-body">
            Architec separates the energy that goes to heating and cooling from the energy your building uses no matter
            what. This is the same example building, month by month.
          </p>
          <div className="mt-12 grid gap-x-16 gap-y-14 lg:grid-cols-[minmax(0,1fr)_20rem]">
            <MonthlyEnergyChart months={analysis.monthlyBreakdown} baseload={analysis.estimatedBaseload} />
            <div className="space-y-9">
              <Note figure={`${Math.round(analysis.baseloadPercent)}%`}>
                of the energy is used all year, whatever the weather. Some of that is normal. Some is equipment running
                when nobody is there.
              </Note>
              <Note figure={flaggedMonths.map((month) => formatMonth(month.month, true).split(" ")[0]).join(" and ")}>
                don’t match the weather. It could be a broken control or a billing mistake, so they’re worth checking.
              </Note>
              <Note figure={formatMoney(analysis.totalCost)}>is what this building spent on energy that year.</Note>
            </div>
          </div>
        </div>
      </section>

      <section>
        <div className="mx-auto grid max-w-[80rem] items-center gap-x-20 gap-y-10 px-5 py-20 sm:px-8 lg:grid-cols-2 lg:py-28">
          <div>
            <h2 className="title">Find out if your building uses too much</h2>
            <p className="mt-6 max-w-lg text-lg leading-relaxed text-body">
              We compare you with similar buildings in a similar climate. The example building uses {timesTypical} times
              as much energy per square foot as a typical one, so there’s plenty to fix.
            </p>
          </div>
          <PeerComparison siteEUI={analysis.siteEUI} median={peer.median_eui} topQuartile={peer.top_quartile_eui} />
        </div>
      </section>

      <section id="how-it-works" className="bg-surface">
        <div className="mx-auto grid max-w-[80rem] gap-x-20 gap-y-12 px-5 py-20 sm:px-8 lg:grid-cols-[2fr_3fr] lg:py-28">
          <div>
            <h2 className="title">How it works</h2>
            <p className="mt-6 max-w-sm text-lg leading-relaxed text-body">
              You don’t need to know anything about energy. Just have last year’s bills handy.
            </p>
          </div>
          <ol className="space-y-10">
            {steps.map((step, index) => (
              <li key={step.title} className="grid grid-cols-[3.5rem_minmax(0,1fr)]">
                <span className="figure text-3xl text-heat-text" aria-hidden>
                  {index + 1}
                </span>
                <div>
                  <h3 className="heading">{step.title}</h3>
                  <p className="mt-2 max-w-xl leading-relaxed text-body">{step.text}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section>
        <div className="mx-auto grid max-w-[80rem] gap-x-20 gap-y-10 px-5 py-20 sm:px-8 lg:grid-cols-[2fr_3fr] lg:py-28">
          <h2 className="title">Common questions</h2>
          <div className="space-y-3">
            {questions.map((item) => (
              <details key={item.question} className="group panel">
                <summary className="flex cursor-pointer list-none items-center justify-between gap-6 p-5 font-semibold [&::-webkit-details-marker]:hidden">
                  {item.question}
                  <span className="text-xl leading-none transition-transform group-open:rotate-45" aria-hidden>
                    +
                  </span>
                </summary>
                <p className="max-w-2xl px-5 pb-5 leading-relaxed text-body">{item.answer}</p>
              </details>
            ))}
          </div>
        </div>
      </section>

      <section className="bg-heat text-ink">
        <div className="mx-auto flex max-w-[80rem] flex-wrap items-end justify-between gap-10 px-5 py-20 sm:px-8 lg:py-28">
          <h2 className="display max-w-3xl">Run a free audit on your building</h2>
          <Link href="/audit" className="btn-primary min-h-14 bg-ink px-7 text-lg text-white hover:bg-ink-raised">
            Start an audit
          </Link>
        </div>
      </section>

      <footer className="bg-ink text-white/75">
        <div className="mx-auto flex max-w-[80rem] flex-wrap justify-between gap-x-10 gap-y-4 px-5 py-10 sm:px-8">
          <p>Architec. Free energy audits for commercial buildings.</p>
          <p className="flex gap-6">
            <Link href="/results?demo=1" className="text-link">
              Example audit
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

function Note({ figure, children }: { figure: string; children: React.ReactNode }) {
  return (
    <div>
      <p className="figure text-3xl">{figure}</p>
      <p className="mt-2 leading-relaxed text-body">{children}</p>
    </div>
  );
}
