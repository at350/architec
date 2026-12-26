"use client";

import { formatMonth } from "@/lib/format";
import { EMPTY_MONTH, monthKey, type TypedField, type TypedMonth } from "@/lib/typed-readings";

interface MonthlyNumbersProps {
  months: string[];
  values: Record<string, TypedMonth>;
  invalidFields: TypedField[];
  /** "Fuels" for a building that uses fuel oil, propane or steam. */
  fuelName?: string;
  /** Without it, the visitor cannot select other months. */
  onLastMonthChange?: (month: string) => void;
  onValuesChange: (values: Record<string, TypedMonth>) => void;
}

/** A table to type the numbers of 12 monthly bills. */
export function MonthlyNumbers({
  months,
  values,
  invalidFields,
  fuelName = "Gas",
  onLastMonthChange,
  onValuesChange,
}: MonthlyNumbersProps) {
  const columns = [
    { field: "kwh", label: "Electricity", unit: "kWh" },
    { field: "therms", label: fuelName, unit: "therms" },
    { field: "cost", label: "Total cost", unit: "$" },
  ] as const;
  const today = new Date();
  const lastMonths = Array.from({ length: 24 }, (_, index) => monthKey(today, -1 - index));

  return (
    <div>
      {onLastMonthChange && (
        <label className="block max-w-64">
          <span className="mb-1.5 block font-semibold">Your latest bill</span>
          <select className="field" value={months.at(-1)} onChange={(event) => onLastMonthChange(event.target.value)}>
            {lastMonths.map((month) => (
              <option key={month} value={month}>
                {formatMonth(month, true)}
              </option>
            ))}
          </select>
        </label>
      )}

      <table className="mt-6 w-full max-w-2xl table-fixed text-left sm:table-auto">
        <caption className="sr-only">Energy use and cost for each month</caption>
        <thead>
          <tr className="align-bottom text-sm">
            <th className="w-9 pb-2 font-semibold sm:w-auto">
              <span className="max-sm:sr-only">Month</span>
            </th>
            {columns.map((column) => (
              <th key={column.field} className={`pb-2 pl-0.5 font-semibold sm:w-auto sm:pl-2 ${column.field === "therms" ? "w-[27%]" : ""}`}>
                {column.label} <span className="font-normal text-muted">({column.unit})</span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {months.map((month) => {
            const typed = values[month] ?? EMPTY_MONTH;
            return (
              <tr key={month}>
                <th scope="row" className="whitespace-nowrap py-1 text-sm font-normal sm:pr-1 sm:text-base">
                  {formatMonth(month)} <br className="sm:hidden" />
                  {month.slice(0, 4)}
                </th>
                {columns.map(({ field, label }) => (
                  <td key={field} className="py-1 pl-0.5 sm:pl-2">
                    <input
                      type="text"
                      inputMode="decimal"
                      autoComplete="off"
                      className="field tabular px-1 sm:px-3"
                      aria-label={`${label}, ${formatMonth(month, true)}`}
                      aria-invalid={invalidFields.includes(`${month}.${field}`)}
                      value={typed[field]}
                      onChange={(event) =>
                        onValuesChange({ ...values, [month]: { ...typed, [field]: event.target.value } })
                      }
                    />
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="mt-4 max-w-xl text-body">
        Leave a field empty if you do not have the number. The audit estimates a cost that you leave empty.
      </p>
    </div>
  );
}
