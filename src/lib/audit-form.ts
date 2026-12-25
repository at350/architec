import type { BuildingInfo } from "./analysis.ts";

/** The number fields of the form, with the limits that the audit service also uses (NewBuildingProfile). */
export const NUMBER_FIELDS = {
  squareFeet: { label: "floor area", min: 100, max: 20_000_000 },
  yearBuilt: { label: "year of construction", min: 1800, max: new Date().getFullYear() },
  floors: { label: "number of floors", min: 1, max: 200 },
  operatingHours: { label: "opening hours", min: 1, max: 168 },
  occupancy: { label: "usual occupancy", min: 1, max: 100 },
} as const;

export type NumberFieldName = keyof typeof NUMBER_FIELDS;

const ADDRESS_STEP = 0;
const DETAILS_STEP = 1;

export interface StepCheck {
  /** Text for the visitor, or "" when the step is correct. */
  message: string;
  invalidFields: string[];
}

function joinWords(words: string[]) {
  return words.length < 3 ? words.join(" and ") : `${words.slice(0, -1).join(", ")}, and ${words.at(-1)}`;
}

/** Checks what the visitor typed in one step of the form. */
export function checkStep(building: BuildingInfo, step: number): StepCheck {
  if (step === ADDRESS_STEP && !building.address.trim()) {
    return { message: "Search for your building and select it in the list.", invalidFields: ["address"] };
  }
  if (step !== DETAILS_STEP) {
    return { message: "", invalidFields: [] };
  }

  const names = Object.keys(NUMBER_FIELDS) as NumberFieldName[];
  const missing = names.filter((name) => !building[name]);
  const outOfRange = names.filter(
    (name) =>
      !missing.includes(name) &&
      (building[name] < NUMBER_FIELDS[name].min || building[name] > NUMBER_FIELDS[name].max),
  );

  const messages: string[] = [];
  if (missing.length > 0) {
    messages.push(`Add the ${joinWords(missing.map((name) => NUMBER_FIELDS[name].label))}.`);
  }
  for (const name of outOfRange) {
    const { label, min, max } = NUMBER_FIELDS[name];
    // A year has no thousands separator.
    const format = (value: number) => (name === "yearBuilt" ? String(value) : value.toLocaleString("en-US"));
    messages.push(`The ${label} must be from ${format(min)} to ${format(max)}.`);
  }
  return { message: messages.join(" "), invalidFields: [...missing, ...outOfRange] };
}

/** Whole numbers only, because the audit service refuses decimals. */
export function parseWholeNumber(text: string): number {
  return Math.round(Number(text)) || 0;
}
