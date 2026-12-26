"use client";

import { useState } from "react";

import { forgetFormDraft } from "@/lib/form-draft";
import { forgetAuditId } from "@/lib/saved-audit";

const FAILED = "The audit was not deleted. Try again in a few minutes.";

/** Let visitors delete their audit and bills. The deletion is permanent, so it needs a second click. */
export function DeleteAudit({ auditId }: { auditId: string }) {
  const [step, setStep] = useState<"closed" | "confirm" | "deleting">("closed");
  const [error, setError] = useState("");

  const deleteAudit = async () => {
    setStep("deleting");
    setError("");
    try {
      const response = await fetch(`/api/audits/${encodeURIComponent(auditId)}`, { method: "DELETE" });
      if (!response.ok) {
        throw new Error(`Status ${response.status}`);
      }
      forgetAuditId();
      forgetFormDraft();
      // A full page load also removes the results from the memory of the page.
      window.location.assign("/results/deleted");
    } catch {
      setError(FAILED);
      setStep("confirm");
    }
  };

  return (
    <section className="mt-16 border-t border-line pt-8" aria-labelledby="delete-audit">
      <h2 id="delete-audit" className="heading">
        Your data
      </h2>
      {step === "closed" ? (
        <>
          <p className="mt-2 text-body">You can delete this audit and the bills that you sent.</p>
          <button type="button" className="btn-secondary mt-5" onClick={() => setStep("confirm")}>
            Delete this audit
          </button>
        </>
      ) : (
        <>
          <p className="mt-2">Delete the results, the report and all bills of this audit? You cannot get them back.</p>
          <div className="mt-5 flex flex-wrap gap-3">
            <button type="button" className="btn-secondary" autoFocus disabled={step === "deleting"} onClick={() => setStep("closed")}>
              Keep the audit
            </button>
            <button type="button" className="btn-primary" disabled={step === "deleting"} onClick={deleteAudit}>
              {step === "deleting" ? "Deleting" : "Delete permanently"}
            </button>
          </div>
        </>
      )}
      <p role="alert" className="mt-3 text-heat-text">
        {error}
      </p>
    </section>
  );
}
