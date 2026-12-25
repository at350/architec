import sites from "./solar-yield-sites.json" with { type: "json" };

export type SolarSite = { name: string; lat: number; lng: number; kwhPerKw: number };

/** Yearly energy in kWh from 1 kW of solar panels on a flat roof, by PVWatts. */
export const SOLAR_SITES: SolarSite[] = sites;

const NEAREST_SITES = 4;

function distanceKm(lat: number, lng: number, site: SolarSite) {
  const radians = Math.PI / 180;
  const a =
    Math.sin(((site.lat - lat) * radians) / 2) ** 2 +
    Math.cos(lat * radians) * Math.cos(site.lat * radians) * Math.sin(((site.lng - lng) * radians) / 2) ** 2;
  return 12_742 * Math.asin(Math.sqrt(a));
}

/** Estimates the yield at a location from the nearest sites. A nearer site has more effect. */
export function estimateSolarYield(lat: number, lng: number, solarSites = SOLAR_SITES) {
  const nearest = solarSites
    .map((site) => ({ site, weight: 1 / Math.max(1, distanceKm(lat, lng, site)) ** 2 }))
    .sort((a, b) => b.weight - a.weight)
    .slice(0, NEAREST_SITES);
  const total = nearest.reduce((sum, item) => sum + item.weight, 0);
  return nearest.reduce((sum, item) => sum + item.weight * item.site.kwhPerKw, 0) / total;
}
