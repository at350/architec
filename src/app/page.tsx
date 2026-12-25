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
    title: "Find your building",
    text: "Type the address. Architec uses it to get the local weather and the correct climate zone.",
  },
  {
    title: "Describe it",
    text: "Give the floor area, the year of construction, the opening hours, and the type of heating and cooling. An estimate is fine.",
  },
  {
    title: "Add your bills",
    text: "Upload electricity and gas bills as PDF files or photos. Twelve months give the best result, but you can start with fewer.",
  },
  {
    title: "Read the results",
    text: "You get the monthly energy use, a comparison with similar buildings, a ranked list of upgrades, and a report that you can save as a PDF.",
  },
];

const questions = [
  {
    question: "Does this replace an energy engineer?",
    answer:
      "No. This is a screening audit. It uses bills, weather, and survey data from similar buildings, and nobody visits the site. Use it to decide where to look first, then get a quote or a site inspection before you spend money.",
  },
  {
    question: "Where does the comparison data come from?",
    answer:
      "From the 2018 Commercial Buildings Energy Consumption Survey (CBECS) of the U.S. Energy Information Administration. Architec picks buildings with a similar use, size, and climate.",
  },
  {
    question: "Which buildings does it work for?",
    answer:
      "Commercial and institutional buildings in the United States: offices, schools, laboratories, shops, hospitals, warehouses, and apartment buildings.",
  },
  {
    question: "What does it cost?",
    answer: "Nothing. Architec is free, and the source code is public.",
  },
];

export default function Home() {
  const { analysis, peer, recommendations } = SAMPLE_AUDIT;
  const yearlySavings = recommendations.reduce((sum, item) => sum + item.estimated_savings_usd, 0);
  const flaggedMonths = analysis.monthlyBreakdown.filter((month) => month.isAnomaly);
  const timesTypical = (analysis.siteEUI / peer.median_eui).toFixed(1);

  return (
    <main>
      <CityHero yearlySavings={yearlySavings} />
      <UpgradeStory recommendations={recommendations} />

      <section className="bg-surface">
        <div className="mx-auto max-w-[80rem] px-5 py-20 sm:px-8 lg:py-28">
          <h2 className="title max-w-3xl">Twelve bills show what one bill hides.</h2>
          <div className="mt-12 grid gap-x-16 gap-y-14 lg:grid-cols-[minmax(0,1fr)_20rem]">
            <MonthlyEnergyChart months={analysis.monthlyBreakdown} baseload={analysis.estimatedBaseload} />
            <div className="space-y-9">
              <Note figure={`${Math.round(analysis.baseloadPercent)}%`}>
                of the energy is always on. It does not change with the weather, so schedules and controls are the
                first thing to examine.
              </Note>
              <Note figure={flaggedMonths.map((month) => formatMonth(month.month, true).split(" ")[0]).join(" and ")}>
                used an amount of energy that the weather does not explain. The audit flags this, so you can look for a
                fault or a billing error.
              </Note>
              <Note figure={formatMoney(analysis.totalCost)}>is the energy cost of this sample building for one year.</Note>
            </div>
          </div>
        </div>
      </section>

      <section>
        <div className="mx-auto grid max-w-[80rem] items-center gap-x-20 gap-y-10 px-5 py-20 sm:px-8 lg:grid-cols-2 lg:py-28">
          <div>
            <h2 className="title">Is that a lot? Ask the neighbors.</h2>
            <p className="mt-6 max-w-lg text-lg leading-relaxed text-body">
              Architec compares each building with surveyed buildings of the same type and climate. The sample building
              uses {timesTypical} times the energy of a typical one.
            </p>
          </div>
          <PeerComparison siteEUI={analysis.siteEUI} median={peer.median_eui} topQuartile={peer.top_quartile_eui} />
        </div>
      </section>

      <section id="how-it-works" className="bg-surface">
        <div className="mx-auto grid max-w-[80rem] gap-x-20 gap-y-12 px-5 py-20 sm:px-8 lg:grid-cols-[2fr_3fr] lg:py-28">
          <div>
            <h2 className="title">How to do an audit</h2>
            <p className="mt-6 max-w-sm text-lg leading-relaxed text-body">
              You do not need an account or an energy background. Get last year&apos;s bills before you start.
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
          <h2 className="title">Questions</h2>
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
          <h2 className="display max-w-3xl">Start with last year&apos;s bills.</h2>
          <Link href="/audit" className="btn-primary min-h-14 bg-ink px-7 text-lg text-white hover:bg-ink-raised">
            Start an audit
          </Link>
        </div>
      </section>

      <footer className="bg-ink text-white/75">
        <div className="mx-auto flex max-w-[80rem] flex-wrap justify-between gap-x-10 gap-y-4 px-5 py-10 sm:px-8">
          <p>Architec. Free energy audits for buildings.</p>
          <p className="flex gap-6">
            <Link href="/results?demo=1" className="text-link">
              Sample audit
            </Link>
            <a href={REPOSITORY_URL} className="text-link">
              Source code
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
