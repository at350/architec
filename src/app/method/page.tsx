import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "How the audit works",
  description: "How Architec reads your bills, corrects for the weather, compares your building and estimates savings.",
};

// These sections describe backend/app/pipeline.py, analytics/ and services/. Change them together.
const SECTIONS = [
  {
    title: "One year of energy",
    paragraphs: [
      "The audit adds your electricity, gas and other fuels for 12 calendar months. If a month has two bills for the same energy, the audit uses the bill that it read best. If a month has bills from more than one year, it uses their average.",
      "If a month has no bill, the audit estimates it and shows a warning.",
      "Fuel oil and propane bills show deliveries, not the use in each month. The audit divides the deliveries between the months with the usual local weather.",
      "To add the electricity and the fuels, the audit changes them to the same unit: 1 kWh is 3.412 kBtu, and 1 therm is 100 kBtu. The total divided by the floor area is the energy use for each square foot.",
    ],
  },
  {
    title: "The effect of the weather",
    paragraphs: [
      "The audit gets daily temperatures from a NOAA weather station near the building. If there are no records for a month, it uses the 30-year average (1991 to 2020) and shows a warning.",
      "It then divides your energy into three parts: energy for heating, energy for cooling, and energy that the building uses in all weather. It tests outdoor temperatures from 45 °F to 75 °F as the point where heating and cooling start, and keeps the one that agrees best with your bills. This needs bills for six months or more.",
      "A month is unusual if its energy use is far from the value for its weather. The difference must also be 10% or more of an average month.",
    ],
  },
  {
    title: "Similar buildings",
    paragraphs: [
      "The comparison uses about 6,300 buildings from the 2018 Commercial Buildings Energy Consumption Survey of the U.S. government.",
      "Buildings count more if they have the same use, climate and region as your building, and a similar size, age, number of floors, occupancy and operating hours.",
      "The rank shows the share of these buildings that use more energy for each square foot. A rank of 80 means that your building uses less energy than 80% of them. The survey has no apartment buildings. For these, the typical value is the ENERGY STAR median of U.S. apartment buildings, and the spread of hotels and dormitories in the survey gives an approximate rank.",
      "A second comparison includes the energy that is lost at power plants and in the grid. It uses the national factors of ENERGY STAR.",
    ],
  },
  {
    title: "Carbon emissions",
    paragraphs: [
      "The audit uses emission factors from the U.S. Environmental Protection Agency. For electricity, it uses the factor of the grid region near the building, because each region makes its electricity in a different way.",
    ],
  },
  {
    title: "Upgrades, costs and savings",
    paragraphs: [
      "The savings of lighting and ventilation upgrades are averages of similar simulated buildings from ComStock, the U.S. model of commercial buildings. They include the extra heating that a building needs when its lights give less heat. Fixed formulas of this app estimate the savings of the other upgrades from your energy use, your energy cost, and the type and age of the building. The audit does not suggest an upgrade for equipment that your heating and cooling system does not have.",
      "If two upgrades act on the same energy, the audit does not count the same savings two times. The savings of all upgrades together are never more than 30% of your energy cost for one year.",
      "Data includes information from the ComStock™ dataset developed by the National Laboratory of the Rockies (NLR) with funding from the U.S. Department of Energy (DOE).",
      "The cost of each upgrade is a typical range from published studies by U.S. national laboratories and the General Services Administration. It is not a price from a contractor. The payback time is the middle of this range divided by the savings of one year. If an upgrade takes more than 20 years to pay back, the audit shows it only when no upgrade is faster.",
      "The net value after 10 years assumes that energy prices increase 3% each year. It uses a discount rate of 8%.",
    ],
  },
  {
    title: "What AI does",
    paragraphs: [
      "AI can read bills that the app cannot read directly, such as photos. It can also explain the results, select upgrades from the calculated list, and write the report. If AI is not available, fixed rules do this work.",
      "AI does not calculate the energy use, the rank, the costs or the savings. But it can read a number on a bill incorrectly, so compare the monthly numbers with your bills.",
    ],
  },
  {
    title: "What the audit cannot tell you",
    paragraphs: [
      "The audit sees only your bills and your answers. It does not see the equipment, the insulation or the condition of the building. Use it to decide where to look first. Before you spend a large amount, have an engineer examine the building.",
    ],
  },
];

export default function MethodPage() {
  return (
    <main className="mx-auto max-w-[80rem] px-5 pb-24 pt-10 sm:px-8 lg:pt-14">
      <h1 className="title">How the audit works</h1>
      <p className="mt-4 max-w-[46rem] text-lg leading-relaxed text-body">
        These are the steps from your bills to the results. You can use them to check the numbers.
      </p>
      <div className="mt-12 max-w-[46rem] space-y-10">
        {SECTIONS.map((section) => (
          <section key={section.title}>
            <h2 className="heading">{section.title}</h2>
            {section.paragraphs.map((paragraph) => (
              <p key={paragraph} className="mt-3 leading-relaxed text-body">
                {paragraph}
              </p>
            ))}
          </section>
        ))}
      </div>
      <Link href="/audit" className="btn-primary mt-12">
        Start an audit
      </Link>
    </main>
  );
}
