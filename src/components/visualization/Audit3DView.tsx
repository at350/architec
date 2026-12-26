"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { useAudit } from "@/context/AuditContext";
import { electricityPrice } from "@/lib/electricity-price";
import { formatMoney } from "@/lib/format";
import type { VisualizationSceneResponse, VisualizationOverlayMode, VisualizationScenario } from "@/lib/visualization";
import { applyScenarioToThermal } from "@/lib/visualization";

const BuildingMapScene = dynamic(() => import("@/components/visualization/BuildingMapScene"), {
  ssr: false,
  loading: () => (
    <p className="flex h-full items-center justify-center text-body">Loading the 3D view</p>
  ),
});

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
  const { analysisResults, auditId, buildingInfo } = useAudit();
  const [data, setData] = useState<VisualizationSceneResponse | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [hovered, setHovered] = useState<HoverCard | null>(null);
  const scenario: VisualizationScenario = "current";
  const overlay = "solar" as VisualizationOverlayMode;
  const month = 0;
  const particlesEnabled = true;

  useEffect(() => {
    if (!auditId) {
      return;
    }

    window.localStorage.setItem("architec.last-visualization-audit-id", auditId);

    let active = true;
    async function loadVisualization() {
      try {
        const response = await fetch(`/api/audits/${auditId}/visualization`, { cache: "no-store" });
        if (!response.ok) {
          throw new Error(`Status ${response.status}`);
        }
        const payload = (await response.json()) as VisualizationSceneResponse;
        if (active) {
          setData(payload);
        }
      } catch {
        if (active) {
          setFailed(true);
        }
      }
    }

    void loadVisualization();

    return () => {
      active = false;
    };
  }, [attempt, auditId]);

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
          {data ? (
            <BuildingMapScene
              data={data}
              scenario={scenario}
              overlay={overlay}
              month={month}
              particlesEnabled={particlesEnabled}
              roofCalibration={DEFAULT_ROOF_CALIBRATION}
              onHoverChange={setHovered}
            />
          ) : (
            <div role="status" className="flex h-full flex-col items-center justify-center p-8 text-center text-body">
              {failed ? (
                <>
                  <p>The 3D view did not load. Check your internet connection, then try again.</p>
                  <button
                    type="button"
                    className="btn-secondary mt-6"
                    onClick={() => {
                      setFailed(false);
                      setAttempt((count) => count + 1);
                    }}
                  >
                    Try again
                  </button>
                </>
              ) : (
                <p>Loading the building</p>
              )}
            </div>
          )}
        </div>

        <div className="space-y-5">
          {data && (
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
                  An estimate from the floor area, the number of floors, the location and{" "}
                  {electricityPrice(analysisResults).fromBills
                    ? "the electricity price on your bills"
                    : "the average U.S. electricity price"}
                  . It does not include the roof shape or shade. The roof colors are an example, not a measurement.
                </p>
              </section>

              <section className="panel p-5">
                <h2 className="font-semibold">Heat loss through the walls and roof</h2>
                <dl className="mt-3 space-y-2">
                  <Row label="Highest loss" value={`${thermalPeak.toFixed(1)} W/m²`} />
                  {analysisResults.prism?.modeled_months.length !== 0 && (
                    <>
                      <Row label="Heating" value={`${analysisResults.heatingPercent}% of energy`} />
                      <Row label="Cooling" value={`${analysisResults.coolingPercent}% of energy`} />
                    </>
                  )}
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
