"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { MonthlyNumbers } from "@/components/ui/MonthlyNumbers";
import { SavedAuditGate } from "@/components/ui/SavedAuditGate";
import { useAudit } from "@/context/AuditContext";
import type { AuditResultsBundle, AuditStatus } from "@/lib/audit-api";
import { waitForAudit } from "@/lib/audit-polling";
import { messageForError, requestJson } from "@/lib/audit-request";
import { readTypedMonths, toTypedMonths } from "@/lib/typed-readings";

export default function CorrectNumbersPage() {
  return (
    <SavedAuditGate>
      <CorrectNumbers />
    </SavedAuditGate>
  );
}

function CorrectNumbers() {
  const router = useRouter();
  const { auditId, utilityReadings, setAuditResults } = useAudit();
  const [{ months, values: readValues }] = useState(() => toTypedMonths(utilityReadings));
  const [values, setValues] = useState(readValues);
  const [showError, setShowError] = useState(false);
  const [requestError, setRequestError] = useState("");
  const [isRunning, setIsRunning] = useState(false);
  const typed = readTypedMonths(months, values);
  const error = (showError && typed.message) || requestError;

  const calculateAgain = async () => {
    setRequestError("");
    if (typed.message) {
      setShowError(true);
      return;
    }

    setIsRunning(true);
    const auditPath = `/api/audits/${auditId}`;
    try {
      await requestJson(`${auditPath}/readings/review`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          readings: typed.readings.map(({ month, kwh, therms, cost }) => ({
            // Keeps the values that the table does not show, such as the peak demand.
            ...utilityReadings.find((reading) => reading.month === month),
            month,
            kwh,
            therms,
            cost,
            // The visitor checked these numbers.
            confidence: 1,
          })),
        }),
      });
      await waitForAudit({
        getStatus: () => requestJson<AuditStatus>(`${auditPath}/status`, { cache: "no-store" }),
      });
      setAuditResults(await requestJson<AuditResultsBundle>(`${auditPath}/results`, { cache: "no-store" }));
      router.push("/results");
    } catch (failure) {
      setRequestError(messageForError(failure));
      setIsRunning(false);
    }
  };

  return (
    <main className="mx-auto max-w-[80rem] px-5 pb-24 pt-10 sm:px-8 lg:pt-14">
      <h1 className="title">Correct the monthly numbers</h1>
      <p className="mb-8 mt-4 max-w-xl text-lg text-body">
        Compare these numbers with your bills. Then calculate the results again. This counts as one of your audits for
        today.
      </p>

      <fieldset disabled={isRunning}>
        <MonthlyNumbers
          months={months}
          values={values}
          invalidFields={showError ? typed.invalidFields : []}
          onValuesChange={setValues}
        />
      </fieldset>

      {error && (
        <p role="alert" className="mt-8 max-w-2xl rounded-md bg-heat-soft px-4 py-3 text-heat-text">
          {error}
        </p>
      )}

      <div className="mt-10 flex flex-wrap items-center gap-3">
        <button type="button" onClick={calculateAgain} disabled={isRunning} className="btn-primary">
          Calculate the results again
        </button>
        <Link href="/results" className="btn-secondary">
          Back to the results
        </Link>
        <p role="status">{isRunning && "The audit is running. Keep this page open."}</p>
      </div>
    </main>
  );
}
