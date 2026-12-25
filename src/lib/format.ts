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
