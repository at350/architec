"use client";

import { useEffect, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";

import { GlassCard } from "@/components/ui/GlassCard";
import { useAudit } from "@/context/AuditContext";
import { loadSavedAudit } from "@/lib/saved-audit";

/** Show a page that needs audit results. After a refresh, get the results from the backend first. */
export function SavedAuditGate({ children }: { children: ReactNode }) {
  const router = useRouter();
  const { analysisResults, setAuditResults } = useAudit();
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const hasResults = Boolean(analysisResults);

  useEffect(() => {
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
    <div className="flex min-h-screen items-center justify-center px-6 pb-16 pt-32">
      <GlassCard strong className="w-full max-w-lg rounded-[2rem] p-8 text-center" role="status">
        {failed ? (
          <>
            <p className="text-[var(--text-secondary)]">We could not open your audit. Your results are not lost.</p>
            <button
              type="button"
              className="btn-primary mt-6"
              onClick={() => {
                setFailed(false);
                setAttempt((count) => count + 1);
              }}
            >
              Try again
            </button>
          </>
        ) : (
          <p className="text-[var(--text-secondary)]">Opening your audit…</p>
        )}
      </GlassCard>
    </div>
  );
}
