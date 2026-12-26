const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const MONTHS_LONG = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];

/** $1,234. Bills have cents, but estimates do not need them. */
export function formatMoney(value: number) {
  const rounded = Math.round(value);
  return `${rounded < 0 ? "-" : ""}$${Math.abs(rounded).toLocaleString("en-US")}`;
}

/** One sentence, or null for audits from before the emissions calculation. */
export function formatEmissions(
  electricityTons: number | null | undefined,
  gasTons: number | null | undefined,
  fuelName = "gas",
) {
  const total = (electricityTons ?? 0) + (gasTons ?? 0);
  if (electricityTons == null || gasTons == null || total <= 0) {
    return null;
  }
  const amount = total < 10 ? total.toFixed(1) : Math.round(total).toLocaleString("en-US");
  const electricShare = Math.round((electricityTons / total) * 100);
  return `The energy use causes about ${amount} metric tons of CO₂ each year: ${electricShare}% from electricity and ${100 - electricShare}% from ${fuelName}.`;
}

/** How well the weather explains the bills. Months in `unusual` are not part of the weather model. */
export function describeWeatherFit(difference: number | null | undefined, unusual: string[], hasModel = true) {
  if (!hasModel) {
    return "There are too few bills to show how much energy depends on the weather. Six months or more are necessary.";
  }
  const months =
    unusual.length > 0
      ? `Look at ${unusual.map((month) => formatMonth(month, true)).join(", ")}. The weather does not explain the energy use. `
      : "";
  if (difference == null) {
    return months.trim() || "The audit found no unusual months.";
  }
  const percent = Math.max(1, Math.round(difference * 100));
  const subject = months ? "In the other months, the" : "The";
  return difference > 0.25
    ? `${months}${subject} weather model is typically ${percent}% different from the bills, so the heating and cooling results are less accurate.`
    : `${months}${subject} weather model agrees with the bills. The typical difference is ${percent}%.`;
}

/** Compares source energy, or returns null for audits from before this comparison. */
export function describeSourceEnergy(sourceEUI: number | null | undefined, median: number | null | undefined) {
  if (!sourceEUI || !median) {
    return null;
  }
  const difference = Math.round((sourceEUI / median - 1) * 100);
  const result =
    Math.abs(difference) < 5
      ? "about the same energy as"
      : difference >= 100
        ? `${(sourceEUI / median).toFixed(1)} times the energy of`
        : `${Math.abs(difference)}% ${difference > 0 ? "more" : "less"} energy than`;
  return `With the losses at power plants included, this building uses ${result} a typical similar building.`;
}

/** 1st, 2nd, 3rd, 11th. */
export function formatOrdinal(value: number) {
  const rounded = Math.round(value);
  const lastTwo = Math.abs(rounded) % 100;
  const suffix = lastTwo >= 11 && lastTwo <= 13 ? "th" : (["th", "st", "nd", "rd"][lastTwo % 10] ?? "th");
  return `${rounded}${suffix}`;
}

/** "2025-12" becomes "Dec", or "December 2025" when long. Other text stays as it is. */
export function formatMonth(month: string, long = false) {
  const match = month.match(/^(\d{4})-(\d{2})/);
  const index = match ? Number(match[2]) - 1 : -1;
  if (!match || index < 0 || index > 11) {
    return month;
  }
  return long ? `${MONTHS_LONG[index]} ${match[1]}` : MONTHS[index];
}

export function formatPayback(years: number | null | undefined) {
  if (years === null || years === undefined) {
    return "Not known";
  }
  if (years < 1) {
    const months = Math.max(1, Math.round(years * 12));
    return `${months} ${months === 1 ? "month" : "months"}`;
  }
  return `${years.toFixed(1)} years`;
}
