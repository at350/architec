"use client";

import { useEffect, useMemo, useRef, useState } from "react";

import { buildAuditManagerOverridePrompt } from "@/lib/elevenlabs-override-prompt";
import {
  buildElevenLabsReportDynamicVariables,
  fitDynamicVariablesForWebWidget
} from "@/lib/elevenlabs-report-chunks";

type Props = {
  reportMarkdown: string;
  buildingAddress?: string;
  /** Changes when audit identity changes; included in Convai remount key. */
  sessionKey?: string;
};

/** When `true`, sends `override-prompt` (requires System prompt overrides in ElevenLabs Security). Default uses `dynamic-variables` only. */
function useOverridePromptFromEnv(): boolean {
  return process.env.NEXT_PUBLIC_ELEVENLABS_USE_OVERRIDE_PROMPT === "true";
}

const PLACEMENT_OPTIONS = [
  "top-left",
  "top",
  "top-right",
  "bottom-left",
  "bottom",
  "bottom-right",
] as const;

function widgetPlacementFromEnv(): (typeof PLACEMENT_OPTIONS)[number] {
  const raw = process.env.NEXT_PUBLIC_ELEVENLABS_WIDGET_PLACEMENT?.trim() ?? "bottom-left";
  return (PLACEMENT_OPTIONS as readonly string[]).includes(raw) ? (raw as (typeof PLACEMENT_OPTIONS)[number]) : "bottom-left";
}

export function AuditManagerWidget({ reportMarkdown, buildingAddress, sessionKey = "default" }: Props) {
  const agentId = process.env.NEXT_PUBLIC_ELEVENLABS_AGENT_ID?.trim();
  const widgetPlacement = useMemo(() => widgetPlacementFromEnv(), []);
  const usePromptOverride = useOverridePromptFromEnv();
  const [embedLoaded, setEmbedLoaded] = useState(false);
  const [loadError, setLoadError] = useState(false);
  const [isOpen, setIsOpen] = useState(false);

  const hasReportText = reportMarkdown.trim().length > 0;

  useEffect(() => {
    if (!agentId) {
      return;
    }
    let cancelled = false;
    void import("@elevenlabs/convai-widget-embed")
      .then(() => {
        if (!cancelled) {
          setEmbedLoaded(true);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          console.error("The voice assistant did not load", err);
          setLoadError(true);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [agentId]);

  const dynamicVariablesJson = useMemo(() => {
    if (usePromptOverride) {
      return "";
    }
    const vars = buildElevenLabsReportDynamicVariables(reportMarkdown, {
      buildingAddress,
    });
    const fitted = fitDynamicVariablesForWebWidget(vars);
    return JSON.stringify(fitted);
  }, [usePromptOverride, reportMarkdown, buildingAddress]);

  const overridePrompt = useMemo(() => {
    if (!usePromptOverride) {
      return "";
    }
    return buildAuditManagerOverridePrompt(reportMarkdown, { buildingAddress });
  }, [usePromptOverride, reportMarkdown, buildingAddress]);

  // The assistant is optional. Without an agent there is nothing to show.
  if (!agentId) {
    return null;
  }

  return (
    <section className="mt-8 print:hidden" aria-labelledby="assistant-title">
      <h2 id="assistant-title" className="font-semibold">
        Ask about this report
      </h2>
      <p className="mt-1 text-body">A voice assistant answers your questions.</p>
      {loadError ? (
        <p role="alert" className="mt-3 text-heat-text">
          The assistant did not load. Refresh the page to try again.
        </p>
      ) : (
        <button
          type="button"
          onClick={() => setIsOpen(!isOpen)}
          disabled={!embedLoaded || !hasReportText}
          aria-expanded={isOpen}
          className="btn-secondary mt-3 w-full"
        >
          {isOpen ? "Close the assistant" : embedLoaded ? "Open the assistant" : "Loading"}
        </button>
      )}
      {embedLoaded && isOpen && (
        <AuditManagerWidgetRenderer
          agentId={agentId}
          usePromptOverride={usePromptOverride}
          overridePrompt={overridePrompt}
          dynamicVariablesJson={dynamicVariablesJson}
        />
      )}
    </section>
  );
}

function AuditManagerWidgetRenderer({
  agentId,
  usePromptOverride,
  overridePrompt,
  dynamicVariablesJson,
}: {
  agentId: string;
  usePromptOverride: boolean;
  overridePrompt: string;
  dynamicVariablesJson: string;
}) {
  const convaiSlotRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const container = convaiSlotRef.current;
    if (!container) return;

    container.innerHTML = "";

    const host = document.createElement("elevenlabs-convai");
    host.setAttribute("agent-id", agentId);
    host.setAttribute("variant", "full");

    if (usePromptOverride) {
      host.setAttribute("override-prompt", overridePrompt);
    } else {
      host.setAttribute("dynamic-variables", dynamicVariablesJson);
    }

    container.appendChild(host);

    return () => {
      container.innerHTML = "";
    };
  }, [agentId, usePromptOverride, overridePrompt, dynamicVariablesJson]);

  return (
    <div
      ref={convaiSlotRef}
      className="fixed bottom-4 right-4 z-50 h-[min(600px,calc(100dvh-2rem))] w-[min(380px,calc(100vw-2rem))] overflow-hidden rounded-lg border border-line bg-surface shadow-xl print:hidden"
    />
  );
}