/** Types for the audit data that the backend calculates. */

export interface UtilityReading {
  month: string;          // "2024-01", "2024-02", etc.
  kwh: number;            // electricity consumption
  therms: number;         // natural gas consumption
  peakKw: number | null;  // peak demand if available
  cost: number;           // total cost
}

export interface BuildingInfo {
  address: string;
  lat: number;
  lng: number;
  buildingType: string;
  squareFeet: number;
  yearBuilt: number;
  floors: number;
  operatingHours: number; // hours per week
  hvacType: string;
  lightingType: string;
  hasRenovations: boolean;
  occupancy: number;      // percentage
}

export interface AnalysisResults {
  totalElectricity: number;    // kWh/year
  totalGas: number;            // therms/year
  totalEnergy: number;         // kBtu/year
  totalCost: number;           // $/year
  siteEUI: number;             // kBtu/ft²
  costPerSqFt: number;        // $/ft²
  electricIntensity: number;   // kWh/ft²
  gasIntensity: number;        // therms/ft² (×1000 for readability)
  loadFactor: number | null;   // average/peak demand ratio
  monthlyBreakdown: MonthlyBreakdown[];
  peakMonth: string;
  lowestMonth: string;
  seasonalVariation: number;   // ratio of peak to lowest
  estimatedBaseload: number;   // kBtu/month — minimum monthly usage
  heatingPercent: number;      // % of energy likely heating
  coolingPercent: number;      // % of energy likely cooling
  baseloadPercent: number;     // % of energy always-on equipment
  annualSavingsOpportunity: number; // estimated $ savings if brought to median
  peerPercentile?: number;
  clusterLabel?: string;
  climateZone?: string;
  /** Metric tons of CO2 equivalent for each year. Older audits do not have them. */
  electricityEmissionsTons?: number | null;
  gasEmissionsTons?: number | null;
  gridRegion?: string | null;
  /** Price of electricity divided by the price of gas, for the same energy. */
  electricGasPriceRatio?: number;
  /** Part of each fuel in totalGas. Only for buildings that use fuel oil, propane or steam. */
  fuelMix?: Record<string, number> | null;
  anomalyCount?: number;
  prism?: {
    base_temperature_f: number;
    r_squared: number;
    /** Typical monthly difference between the model and the bills. Older audits do not have it. */
    cv_rmse?: number | null;
    baseload_kbtu_per_month: number;
    heating_slope_kbtu_per_hdd: number;
    cooling_slope_kbtu_per_cdd: number;
    modeled_months: string[];
  };
}

export interface MonthlyBreakdown {
  month: string;
  label: string;         // "Jan 2024", "Feb 2024"
  electricKbtu: number;
  gasKbtu: number;
  totalKbtu: number;
  cost: number;
  isAnomaly: boolean;
}
