import type { Metadata } from "next";
import { ArrowUpRight, Plus } from "lucide-react";
import Image from "next/image";
import Link from "next/link";

import { MonthlyEnergyChart } from "@/components/charts/MonthlyEnergyChart";
import { AddressStart } from "@/components/site/AddressStart";
import { CityHero } from "@/components/site/CityHero";
import { FixExplorer } from "@/components/site/FixExplorer";
import { HeatGlass } from "@/components/site/HeatGlass";
import { StepPreview, type StepName } from "@/components/site/StepPreview";
import { exampleFixes } from "@/lib/example-fixes";
import { SAMPLE_AUDIT } from "@/lib/sample-audit";

export const metadata: Metadata = { alternates: { canonical: "/" } };

const REPOSITORY_URL = "https://github.com/at350/architec";

const steps: Array<{ preview: StepName; title: string }> = [
  { preview: "address", title: "Enter your address" },
  { preview: "bills", title: "Upload your bills" },
  { preview: "results", title: "See what to fix" },
];

const questions = [
  {
    question: "Is it really free?",
    answer: "Yes. It’s open source, and there’s no account to create.",
  },
  {
    question: "How accurate is it?",
    answer: "Treat it as a first estimate. Get a quote or an engineer’s opinion before you spend real money.",
  },
  {
    question: "Which buildings does it work for?",
    answer: "Commercial and institutional buildings in the U.S. It isn’t built for single-family homes.",
  },
  {
    question: "What do you compare my building to?",
    answer: "Similar buildings in a similar climate, from a 2018 federal survey (CBECS).",
  },
];

export default function Home() {
  const { analysis, peer, recommendations } = SAMPLE_AUDIT;
  const fixes = exampleFixes(recommendations);
  const timesTypical = (analysis.siteEUI / peer.median_eui).toFixed(1);
  const alwaysOn = Math.round(analysis.baseloadPercent);

  return (
    <main>
      <CityHero results={fixes} />

      <section className="mx-auto max-w-[92rem] px-2 pt-24 sm:px-3 lg:pt-36">
        <div className="flex flex-wrap items-end justify-between gap-x-10 gap-y-3 px-3 pb-8 sm:px-6 lg:pb-12">
          <h2 className="display">What you get</h2>
          <p className="text-body">Example: an 800,000 sq ft university building</p>
        </div>

        <div className="grid gap-2 sm:gap-3 lg:grid-cols-12">
          <div className="flex flex-col overflow-hidden rounded-[1.75rem] bg-ink p-3 text-white lg:col-span-7">
            <h3 className="title relative z-10 p-3 sm:p-5">
              Fixes, ranked
              <br />
              by savings
            </h3>
            <FixExplorer fixes={fixes} />
          </div>

          <div className="grid gap-2 sm:gap-3 lg:col-span-5 lg:grid-rows-[1.25fr_1fr]">
            <div className="relative min-h-72 overflow-hidden rounded-[1.75rem] bg-[#1b0f3c] p-6 text-white sm:p-8">
              <HeatGlass top={0.56} className="absolute inset-0" />
              <h3 className="relative">
                <span className="figure block text-[clamp(6rem,11vw,10rem)]">{timesTypical}×</span>
                <span className="heading mt-3 block">the energy of a typical building</span>
              </h3>
            </div>
            <div className="flex flex-col justify-between gap-8 rounded-[1.75rem] bg-surface p-6 sm:p-8">
              <h3 className="title">{alwaysOn}% never turns off</h3>
              <div className="grid grid-cols-[repeat(20,minmax(0,1fr))] gap-1 sm:gap-1.5" aria-hidden>
                {Array.from({ length: 100 }, (_, index) => (
                  <span
                    key={index}
                    className={`aspect-square rounded-[30%] ${index < alwaysOn ? "bg-heat" : "bg-page"}`}
                  />
                ))}
              </div>
            </div>
          </div>

          <div className="grow-bars min-w-0 rounded-[1.75rem] bg-surface p-6 sm:p-8 lg:col-span-7">
            <h3 className="title mb-8">Bills that look wrong</h3>
            <MonthlyEnergyChart months={analysis.monthlyBreakdown} baseload={analysis.estimatedBaseload} />
          </div>

          <div className="group relative flex min-h-96 flex-col overflow-hidden rounded-[1.75rem] bg-heat p-6 text-ink sm:p-8 lg:col-span-5">
            <div className="flex items-start justify-between gap-4">
              <h3 className="title">A report to share</h3>
              <span className="flex size-12 shrink-0 items-center justify-center rounded-full bg-ink text-white transition-transform duration-300 group-hover:rotate-45">
                <ArrowUpRight className="size-5" aria-hidden />
              </span>
            </div>
            <Image
              src="/landing/report.webp"
              alt="The first page of the example report"
              width={1200}
              height={900}
              sizes="(min-width: 1024px) 40rem, 100vw"
              className="absolute left-[12%] top-44 w-[100%] max-w-none rotate-[-4deg] rounded-2xl shadow-[0_24px_60px_rgb(60_16_0/0.35)] transition-transform duration-500 ease-out group-hover:-translate-y-3 group-hover:rotate-[-2deg]"
            />
            <Link
              href="/report?demo=1"
              className="absolute inset-0 rounded-[1.75rem] focus-visible:-outline-offset-4 focus-visible:outline-ink"
              aria-label="Read the example report"
            />
          </div>
        </div>
      </section>

      <section id="how-it-works" className="mx-auto max-w-[92rem] px-2 pt-28 sm:px-3 lg:pt-40">
        <h2 className="display px-3 pb-8 sm:px-6 lg:pb-12">Three steps</h2>
        <ol className="grid gap-2 sm:gap-3 md:grid-cols-3">
          {steps.map((step, index) => (
            <li key={step.title} className="rounded-[1.75rem] bg-surface p-3">
              <StepPreview name={step.preview} />
              <h3 className="heading flex gap-3 px-3 pb-3 pt-5">
                <span className="text-muted">{index + 1}</span>
                {step.title}
              </h3>
            </li>
          ))}
        </ol>
      </section>

      <section className="mx-auto max-w-3xl px-3 pt-28 lg:pt-40">
        <h2 className="title pb-8 text-center">Questions</h2>
        <div className="space-y-2">
          {questions.map((item) => (
            <details key={item.question} name="questions" className="smooth-details group rounded-3xl bg-surface">
              <summary className="flex cursor-pointer list-none items-center justify-between gap-6 rounded-3xl px-6 py-5 text-lg font-medium [&::-webkit-details-marker]:hidden">
                {item.question}
                <Plus className="size-5 shrink-0 transition-transform duration-300 group-open:rotate-45" aria-hidden />
              </summary>
              <p className="px-6 pb-6 text-body">{item.answer}</p>
            </details>
          ))}
        </div>
      </section>

      <section className="px-2 pt-28 sm:px-3 lg:pt-40">
        <div className="relative overflow-hidden rounded-[1.75rem] bg-[#1b0f3c] px-4 pb-52 pt-20 text-center text-white lg:pb-72 lg:pt-28">
          <HeatGlass className="absolute inset-0" />
          <h2 className="display relative">Audit your building</h2>
          <AddressStart className="relative mx-auto mt-10 max-w-lg text-left" />
        </div>
      </section>

      <footer className="overflow-hidden">
        <div className="flex flex-wrap justify-between gap-x-10 gap-y-3 px-5 pt-8 text-body sm:px-9">
          <p>Free and open source</p>
          <p className="flex gap-6">
            <Link href="/results?demo=1" className="hover:text-ink hover:underline">
              Example
            </Link>
            <Link href="/method" className="hover:text-ink hover:underline">
              Method
            </Link>
            <a href={REPOSITORY_URL} className="hover:text-ink hover:underline">
              GitHub
            </a>
          </p>
        </div>
        <p
          className="-mb-[0.2em] mt-6 select-none text-center text-[25.5vw] font-semibold leading-[0.95] tracking-[-0.055em]"
          aria-hidden
        >
          Architec
        </p>
      </footer>
    </main>
  );
}
