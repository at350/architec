"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { useAudit } from "@/context/AuditContext";
import { formatMoney } from "@/lib/format";
import type { VisualizationSceneResponse, VisualizationOverlayMode, VisualizationScenario } from "@/lib/visualization";
import { applyScenarioToThermal } from "@/lib/visualization";

const MapboxThreeScene = dynamic(() => import("@/components/visualization/MapboxThreeScene"), {
  ssr: false,
  loading: () => (
    <p className="flex h-full items-center justify-center text-body">Loading the 3D view</p>
  ),
});

const MAPBOX_TOKEN = process.env.NEXT_PUBLIC_MAPBOX_TOKEN || "";

type HoverCard = {
  title: string;
  detail: string;
};

const DEFAULT_ROOF_CALIBRATION = {
  offsetX: 0,
  offsetY: -0.088,
  scaleX: 1,
  scaleY: 1,
  flipX: false,
  flipY: false,
};

export default function Audit3DView() {
  const router = useRouter();
  const { analysisResults, auditId, buildingInfo } = useAudit();
  const [data, setData] = useState<VisualizationSceneResponse | null>(null);
  const [error, setError] = useState("");
  const [hovered, setHovered] = useState<HoverCard | null>(null);
  const scenario: VisualizationScenario = "current";
  const overlay = "solar" as VisualizationOverlayMode;
  const month = 0;
  const particlesEnabled = true;

  useEffect(() => {
    if (!analysisResults || !auditId) {
      router.push("/audit");
    }
  }, [analysisResults, auditId, router]);

  useEffect(() => {
    if (!auditId) {
      return;
    }

    window.localStorage.setItem("architec.last-visualization-audit-id", auditId);

    let active = true;
    async function loadVisualization() {
      setError("");

      try {
        const response = await fetch(`/api/audits/${auditId}/visualization`, { cache: "no-store" });
        if (!response.ok) {
          throw new Error((await response.json()).error || "The 3D view did not load.");
        }
        const payload = (await response.json()) as VisualizationSceneResponse;
        if (active) {
          setData(payload);
        }
      } catch (fetchError) {
        if (active) {
          setError(fetchError instanceof Error ? fetchError.message : "The 3D view did not load.");
        }
      }
    }

    void loadVisualization();

    return () => {
      active = false;
    };
  }, [auditId]);

  const thermalSurfaces = useMemo(() => {
    if (!data) {
      return [];
    }
    return applyScenarioToThermal(data.thermal, scenario, month || 7);
  }, [data, scenario, month]);

  const thermalPeak = useMemo(() => {
    let peak = 0;
    for (const surface of thermalSurfaces) {
      for (let i = 0; i < surface.patchValues.length; i++) {
        if (surface.patchValues[i] > peak) peak = surface.patchValues[i];
      }
    }
    return peak;
  }, [thermalSurfaces]);

  const roofSummary = data?.solar.roofStats;

  if (!analysisResults || !auditId) {
    return null;
  }

  const statusText = !MAPBOX_TOKEN
    ? "The 3D view is not set up on this site. It needs a Mapbox token."
    : error || (data ? "" : "Loading the building");

  return (
    <main className="mx-auto max-w-[80rem] px-5 pb-24 pt-10 sm:px-8 lg:pt-14">
      <div className="flex flex-wrap items-end justify-between gap-6">
        <div>
          <h1 className="title">Your building in 3D</h1>
          <p className="mt-3 text-lg text-body">{buildingInfo.address}</p>
        </div>
        <Link href="/results" className="btn-secondary">
          Back to the results
        </Link>
      </div>

      <div className="mt-10 grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="panel h-[min(42rem,75vh)] overflow-hidden">
          {data && !statusText ? (
            <MapboxThreeScene
              data={data}
              scenario={scenario}
              overlay={overlay}
              month={month}
              particlesEnabled={particlesEnabled}
              roofCalibration={DEFAULT_ROOF_CALIBRATION}
              onHoverChange={setHovered}
            />
          ) : (
            <p role="status" className="flex h-full items-center justify-center p-8 text-center text-body">
              {statusText}
            </p>
          )}
        </div>

        <div className="space-y-5">
          {data && !statusText && (
            <section className="panel p-5" aria-live="polite">
              <h2 className="font-semibold">{hovered?.title ?? "Point at the roof or a wall"}</h2>
              <p className="mt-1 text-body">{hovered?.detail ?? "The numbers for that part show here. Drag to turn the building."}</p>
            </section>
          )}

          {data && (
            <>
              <section className="panel p-5">
                <h2 className="font-semibold">Solar panels on the roof</h2>
                <dl className="mt-3 space-y-2">
                  <Row label="Savings a year" value={formatMoney(roofSummary?.estimatedAnnualSavingsUsd ?? 0)} />
                  <Row label="Energy a year" value={`${Math.round(roofSummary?.estimatedAnnualKwh ?? 0).toLocaleString("en-US")} kWh`} />
                  <Row label="Panels" value={(roofSummary?.maxArrayPanelsCount ?? 0).toLocaleString("en-US")} />
                  <Row label="Roof area" value={`${Math.round(roofSummary?.areaMeters2 ?? 0).toLocaleString("en-US")} m²`} />
                </dl>
                <p className="mt-4 text-sm text-body">
                  {data.solar.source === "google_solar"
                    ? "From Google Solar measurements of this roof."
                    : "An estimate. Google Solar has no measurements for this roof."}
                </p>
              </section>

              <section className="panel p-5">
                <h2 className="font-semibold">Heat loss through the walls and roof</h2>
                <dl className="mt-3 space-y-2">
                  <Row label="Highest loss" value={`${thermalPeak.toFixed(1)} W/m²`} />
                  <Row label="Heating" value={`${analysisResults.heatingPercent}% of energy`} />
                  <Row label="Cooling" value={`${analysisResults.coolingPercent}% of energy`} />
                </dl>
                <p className="mt-4 text-sm text-body">
                  An estimate from the age and shape of the building. It is not a measurement.
                </p>
              </section>
            </>
          )}
        </div>
      </div>
    </main>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-baseline justify-between gap-4">
      <dt className="text-body">{label}</dt>
      <dd className="tabular font-semibold">{value}</dd>
    </div>
  );
}
