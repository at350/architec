import math
from typing import Any

from ..schemas import SceneSolar, VisualizationGrid


SOLAR_GRID_RADIUS = 175.0
SOLAR_GRID_SIZE = 350
# The website uses the same values in src/lib/solar-estimate.ts.
USABLE_ROOF_SHARE = 0.72
PANEL_AREA_M2 = 2.1
PANEL_KW = 0.375
SYSTEM_EFFICIENCY = 0.82
USD_PER_KWH = 0.14


def build_solar_estimate(building: Any) -> SceneSolar:
    floors = getattr(building, "floors", 1) or 1
    square_feet = getattr(building, "squareFeet", 1000)
    lat = getattr(building, "lat", 0.0)
    
    roof_area = max(40.0, (square_feet / max(1, floors)) * 0.092903)
    lat_bias = max(0.5, 1.0 - abs(lat - 37) / 40.0)
    
    annual_values = []
    mask_values = []
    
    for row in range(SOLAR_GRID_SIZE):
        for col in range(SOLAR_GRID_SIZE):
            nx = col / (SOLAR_GRID_SIZE - 1)
            ny = row / (SOLAR_GRID_SIZE - 1)
            radial = 1.0 - math.hypot(nx - 0.5, ny - 0.5) * 1.25
            ripple = math.sin(nx * math.pi * 2.2) * 0.08 + math.cos(ny * math.pi * 2.8) * 0.06
            val = max(0, radial + ripple) * 850 * lat_bias + 320
            annual_values.append(round(val, 3))
            mask_values.append(1.0 if (0.08 < nx < 0.92 and 0.08 < ny < 0.92) else 0.0)

    annual_flux_grid = VisualizationGrid(width=SOLAR_GRID_SIZE, height=SOLAR_GRID_SIZE, values=annual_values)
    roof_mask_grid = VisualizationGrid(width=SOLAR_GRID_SIZE, height=SOLAR_GRID_SIZE, values=mask_values)
    
    monthly_flux_grids = []
    for month in range(1, 13):
        m_vals = [round(v * (0.72 + math.sin((month / 12) * math.pi) * 0.2), 4) for v in annual_values]
        monthly_flux_grids.append({
            "month": month,
            "width": SOLAR_GRID_SIZE,
            "height": SOLAR_GRID_SIZE,
            "values": m_vals
        })
        
    array_area = roof_area * USABLE_ROOF_SHARE
    panels = round(array_area / PANEL_AREA_M2)
    sunshine_hours = 1180 * lat_bias
    annual_kwh = round(panels * PANEL_KW * sunshine_hours * SYSTEM_EFFICIENCY)

    return SceneSolar(
        source="estimate",
        imageryDate=None,
        imageryProcessedDate=None,
        roofStats={
            "areaMeters2": round(roof_area, 2),
            "groundAreaMeters2": round(roof_area * 0.78, 2),
            "sunshineQuantiles": [420, 560, 680, 780, 900, 1020, 1120, 1210, 1310, 1410, 1500],
            "maxArrayPanelsCount": panels,
            "maxArrayAreaMeters2": round(array_area, 2),
            "maxSunshineHoursPerYear": round(sunshine_hours, 2),
            "estimatedAnnualKwh": annual_kwh,
            "estimatedAnnualSavingsUsd": round(annual_kwh * USD_PER_KWH),
        },
        roofSegmentStats=[],
        annualFluxGrid=annual_flux_grid,
        monthlyFluxGrids=monthly_flux_grids,
        roofMaskGrid=roof_mask_grid,
        gridRadiusMeters=SOLAR_GRID_RADIUS
    )


class SolarOverlayBuilder:
    @staticmethod
    def build(building: Any) -> SceneSolar:
        return build_solar_estimate(building)
