import type { UtilityReading } from "./analysis";

import { formatMonth } from "./format.ts";

/** What the visitor typed for one month. Text, so that an incorrect number stays visible. */
export interface TypedMonth {
  kwh: string;
  therms: string;
  cost: string;
}

export const EMPTY_MONTH: TypedMonth = { kwh: "", therms: "", cost: "" };

// A larger value is almost always a typing error. The largest U.S. buildings use less in one month.
const MAX_VALUE = 1_000_000_000;

/** The month as "YYYY-MM", with an offset in months. Offset -1 is the last complete month. */
export function monthKey(date: Date, offset = 0): string {
  const index = date.getFullYear() * 12 + date.getMonth() + offset;
  return `${Math.floor(index / 12)}-${String((index % 12) + 1).padStart(2, "0")}`;
}

/** The 12 months that end with the given month, oldest first. */
export function yearEndingWith(lastMonth: string): string[] {
  const [year, month] = lastMonth.split("-").map(Number);
  return Array.from({ length: 12 }, (_, index) => monthKey(new Date(year, month - 1, 1), index - 11));
}

/** The number, 0 for an empty field, or null if the text is not a permitted number. */
function parseAmount(text: string): number | null {
  const cleaned = text.trim().replace(/^\$/, "");
  if (cleaned === "") {
    return 0;
  }
  // A comma is only correct before three digits. Without this check, "1.234,5" becomes 1.2345.
  const isNumber = /^(\d+|\d{1,3}(,\d{3})+)\.?\d*$|^\.\d+$/.test(cleaned);
  const value = isNumber ? Number(cleaned.replaceAll(",", "")) : NaN;
  return value <= MAX_VALUE ? value : null;
}

export type TypedField = `${string}.${keyof TypedMonth}`;

/** Changes the typed numbers to readings. Months with no numbers are left out. */
export function readTypedMonths(
  months: string[],
  values: Record<string, TypedMonth>,
): { readings: UtilityReading[]; message: string; invalidFields: TypedField[] } {
  const readings: UtilityReading[] = [];
  const invalidFields: TypedField[] = [];
  const costOnly: string[] = [];

  for (const month of months) {
    const typed = values[month] ?? EMPTY_MONTH;
    const [kwh, therms, cost] = (["kwh", "therms", "cost"] as const).map((field) => {
      const value = parseAmount(typed[field]);
      if (value === null) {
        invalidFields.push(`${month}.${field}`);
      }
      return value ?? 0;
    });
    if (kwh > 0 || therms > 0) {
      readings.push({ month, kwh, therms, peakKw: null, cost });
    } else if (cost > 0) {
      costOnly.push(month);
      invalidFields.push(`${month}.kwh`, `${month}.therms`);
    }
  }

  const names = (list: string[]) => [...new Set(list)].map((month) => formatMonth(month, true)).join(", ");
  const notNumbers = invalidFields.map((field) => field.split(".")[0]).filter((month) => !costOnly.includes(month));
  let message = "";
  if (notNumbers.length > 0) {
    message = `Use only positive numbers, such as 12500 or 1,850.75, for ${names(notNumbers)}.`;
  } else if (costOnly.length > 0) {
    message = `Add the electricity or the gas for ${names(costOnly)}.`;
  } else if (readings.length === 0) {
    message = "Type the electricity or the gas for one month or more.";
  }
  return { readings, message, invalidFields };
}

/** The readings of an audit as text to correct. Includes the empty months of the latest year. */
export function toTypedMonths(readings: UtilityReading[]): { months: string[]; values: Record<string, TypedMonth> } {
  const values = Object.fromEntries(
    readings.map(({ month, kwh, therms, cost }) => [
      month,
      { kwh: kwh ? String(kwh) : "", therms: therms ? String(therms) : "", cost: cost ? String(cost) : "" },
    ]),
  );
  const billed = Object.keys(values).sort();
  const months = billed.length > 0 ? [...new Set([...billed, ...yearEndingWith(billed[billed.length - 1])])].sort() : [];
  return { months, values };
}

/** A reading as the backend saved it, with values that the table does not show. */
interface SavedReading extends UtilityReading {
  other_fuels?: Record<string, number>;
  electric_cost?: number | null;
  gas_cost?: number | null;
}

/** The saved reading of a month with the numbers of the visitor, in the format of the backend. */
export function correctReading(saved: SavedReading | undefined, { month, kwh, therms, cost }: UtilityReading): Partial<SavedReading> {
  // The visitor checked these numbers.
  const corrected = { ...saved, month, kwh, therms, cost, confidence: 1 };
  if (saved && saved.kwh === kwh && saved.therms === therms && saved.cost === cost) {
    return corrected;
  }
  // `therms` is the total of all fuels. Oil, propane and steam keep their part of the new total.
  const scale = saved && saved.therms > 0 ? therms / saved.therms : 0;
  const otherFuels = Object.entries(saved?.other_fuels ?? {}).map(([fuel, amount]) => [fuel, amount * scale]);
  return {
    ...corrected,
    other_fuels: Object.fromEntries(scale > 0 ? otherFuels : []),
    // The bills gave these two parts of the cost. They do not agree with the new numbers.
    electric_cost: null,
    gas_cost: null,
  };
}
