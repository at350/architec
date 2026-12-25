"use client";

import { useAudit } from "@/context/AuditContext";

/** Say "Weather-aware" only if all months have measured weather. */
export function WeatherLabel() {
  const { weatherFeatures } = useAudit();
  const isMeasured = weatherFeatures.length > 0 && weatherFeatures.every((month) => month.source === "noaa");
  return <>{isMeasured ? "Weather-aware" : "Average weather"}</>;
}
