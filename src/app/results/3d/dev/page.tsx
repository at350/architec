"use client";

import dynamic from "next/dynamic";

const VisualizationDevPage = dynamic(() => import("@/components/visualization/VisualizationDevPage"), {
  ssr: false,
});

export default function Results3DDevPage() {
  return <VisualizationDevPage />;
}
