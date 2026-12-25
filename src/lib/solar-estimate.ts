import type { AuditResultsBundle } from "@/lib/audit-api";
import type {
  GeoBounds,
  SolarVisualization,
  VisualizationEntrance,
  VisualizationGrid,
  VisualizationSceneResponse,
} from "@/lib/visualization";
import { inferBuildingHeightMeters } from "@/lib/visualization";

const SOLAR_GRID_RADIUS = 175;
const SOLAR_GRID_SIZE = 160;
const USABLE_ROOF_SHARE = 0.72;
const PANEL_AREA_M2 = 2.1;
const PANEL_KW = 0.375;
const SYSTEM_EFFICIENCY = 0.82;
const USD_PER_KWH = 0.14;

function boundsFromCenter(lat: number, lng: number, radiusMeters: number): GeoBounds {
  const metersPerDegreeLat = 111_320;
  const metersPerDegreeLng = Math.max(1, 111_320 * Math.cos((lat * Math.PI) / 180));
  const latDelta = radiusMeters / metersPerDegreeLat;
  const lngDelta = radiusMeters / metersPerDegreeLng;
  return {
    west: lng - lngDelta,
    south: lat - latDelta,
    east: lng + lngDelta,
    north: lat + latDelta,
  };
}

/**
 * A simple estimate from the floor area, the number of floors and the latitude. It does not
 * know the shape of the roof, or the shade on it.
 */
export function buildSolarEstimate(results: AuditResultsBundle): SolarVisualization {
  const roofAreaMeters2 = Math.max(
    40,
    (results.building.squareFeet / Math.max(1, results.building.floors || 1)) * 0.092903,
  );
  const estimatedHalfSpanMeters = Math.max(38, Math.sqrt(roofAreaMeters2) * 0.8);
  const bounds = boundsFromCenter(results.building.lat, results.building.lng, estimatedHalfSpanMeters + 28);
  const latBias = Math.max(0.5, 1 - Math.abs(results.building.lat - 37) / 40);
  const annualValues: number[] = [];
  const maskValues: number[] = [];

  for (let row = 0; row < SOLAR_GRID_SIZE; row += 1) {
    for (let col = 0; col < SOLAR_GRID_SIZE; col += 1) {
      const nx = col / (SOLAR_GRID_SIZE - 1);
      const ny = row / (SOLAR_GRID_SIZE - 1);
      const centerDist = Math.hypot(nx - 0.5, ny - 0.5);
      const radial = Math.max(0, 1 - centerDist * 1.6);
      const ridgeLine = Math.exp(-Math.pow((ny - 0.48) * 8, 2)) * 0.35;
      const segSouth = ny > 0.48 ? Math.cos((ny - 0.48) * Math.PI * 1.1) * 0.4 : 0;
      const segNorth = ny <= 0.48 ? Math.cos((0.48 - ny) * Math.PI * 1.3) * 0.25 : 0;
      const edgeFalloff = Math.min(Math.min(nx, 1 - nx) * 4, Math.min(ny, 1 - ny) * 4);
      const feature1 = Math.exp(-Math.pow((nx - 0.25) * 12, 2) - Math.pow((ny - 0.3) * 12, 2)) * -0.5;
      const feature2 = Math.exp(-Math.pow((nx - 0.7) * 10, 2) - Math.pow((ny - 0.65) * 10, 2)) * -0.3;
      const texture =
        Math.sin(nx * Math.PI * 5.3) * Math.cos(ny * Math.PI * 4.7) * 0.08 +
        Math.sin((nx + ny) * Math.PI * 7.1) * 0.05;

      const intensity = (radial * 0.5 + ridgeLine + segSouth + segNorth + feature1 + feature2 + texture) * Math.min(1, edgeFalloff);
      annualValues.push(Number((Math.max(0, intensity) * 850 * latBias + 200).toFixed(3)));

      const inRoof = nx > 0.12 && nx < 0.88 && ny > 0.12 && ny < 0.88;
      maskValues.push(inRoof ? 1 : 0);
    }
  }

  const annualFluxGrid = {
    width: SOLAR_GRID_SIZE,
    height: SOLAR_GRID_SIZE,
    values: annualValues,
  } satisfies VisualizationGrid;
  const roofMaskGrid = {
    width: SOLAR_GRID_SIZE,
    height: SOLAR_GRID_SIZE,
    values: maskValues,
  } satisfies VisualizationGrid;
  const monthlyFluxGrids = Array.from({ length: 12 }, (_, index) => ({
    month: index + 1,
    width: SOLAR_GRID_SIZE,
    height: SOLAR_GRID_SIZE,
    values: annualValues.map((value) =>
      Number((value * (0.72 + Math.sin((((index + 1) / 12) * Math.PI)) * 0.2)).toFixed(4)),
    ),
  }));

  const maxArrayAreaMeters2 = roofAreaMeters2 * USABLE_ROOF_SHARE;
  const maxArrayPanelsCount = Math.round(maxArrayAreaMeters2 / PANEL_AREA_M2);
  const maxSunshineHoursPerYear = 1180 * latBias;
  const estimatedAnnualKwh = Math.round(maxArrayPanelsCount * PANEL_KW * maxSunshineHoursPerYear * SYSTEM_EFFICIENCY);

  return {
    source: "estimate",
    imageryDate: null,
    imageryProcessedDate: null,
    gridBounds: bounds,
    buildingBounds: bounds,
    renderBounds: bounds,
    solarGrid: annualFluxGrid,
    observedSolarGrid: annualFluxGrid,
    coverageGrid: roofMaskGrid,
    confidenceGrid: roofMaskGrid,
    sourceBuildings: [
      {
        id: "estimate",
        bounds: bounds,
        center: { lat: results.building.lat, lng: results.building.lng },
      },
    ],
    roofStats: {
      areaMeters2: Number(roofAreaMeters2.toFixed(2)),
      groundAreaMeters2: Number((roofAreaMeters2 * 0.78).toFixed(2)),
      sunshineQuantiles: [420, 560, 680, 780, 900, 1020, 1120, 1210, 1310, 1410, 1500],
      maxArrayPanelsCount,
      maxArrayAreaMeters2: Number(maxArrayAreaMeters2.toFixed(2)),
      maxSunshineHoursPerYear: Number(maxSunshineHoursPerYear.toFixed(2)),
      estimatedAnnualKwh,
      estimatedAnnualSavingsUsd: Math.round(estimatedAnnualKwh * USD_PER_KWH),
    },
    roofSegmentStats: [],
    annualFluxGrid,
    monthlyFluxGrids,
    observedMonthlyFluxGrids: monthlyFluxGrids,
    roofMaskGrid,
    gridRadiusMeters: SOLAR_GRID_RADIUS,
  };
}

export function buildVisualizationResponse(
  results: AuditResultsBundle,
  solar: SolarVisualization,
  thermal: VisualizationSceneResponse["thermal"],
  entrances: VisualizationEntrance[],
): VisualizationSceneResponse {
  return {
    building: {
      lat: results.building.lat,
      lng: results.building.lng,
      floors: results.building.floors,
      squareFeet: results.building.squareFeet,
      inferredHeightMeters: inferBuildingHeightMeters(results.building.floors),
    },
    solar,
    thermal,
    entrances,
  };
}
