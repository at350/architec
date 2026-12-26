"use client";

import { useEffect, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";

import { useAudit } from "@/context/AuditContext";
import { isSavedAuditRunning, loadSavedAudit } from "@/lib/saved-audit";

/** Show a page that needs audit results. After a refresh, get the results from the backend first. */
export function SavedAuditGate({ children }: { children: ReactNode }) {
  const router = useRouter();
  const { analysisResults, setAuditResults } = useAudit();
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const hasResults = Boolean(analysisResults);

  useEffect(() => {
    if (isSavedAuditRunning()) {
      // The visitor left the page during a new calculation, so these results are old. The audit page waits for the new ones.
      router.replace("/audit");
      return;
    }
    if (hasResults) {
      return;
    }

    let active = true;
    void loadSavedAudit().then((saved) => {
      if (!active) {
        return;
      }
      if (saved.kind === "found") {
        setAuditResults(saved.results);
      } else if (saved.kind === "none") {
        router.replace("/audit");
      } else {
        setFailed(true);
      }
    });

    return () => {
      active = false;
    };
  }, [attempt, hasResults, router, setAuditResults]);

  if (hasResults) {
    return children;
  }

  return (
    <main className="mx-auto max-w-2xl px-5 py-16 sm:px-8 lg:py-24">
      <div role="status">
        {failed ? (
          <>
            <h1 className="title">Your audit did not open</h1>
            <p className="mt-4 text-lg text-body">Your results are not lost. The connection did not work.</p>
            <button
              type="button"
              className="btn-primary mt-8"
              onClick={() => {
                setFailed(false);
                setAttempt((count) => count + 1);
              }}
            >
              Try again
            </button>
          </>
        ) : (
          <p className="text-lg text-body">Opening your audit</p>
        )}
      </div>
    </main>
  );
}
