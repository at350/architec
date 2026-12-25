// Makes src/lib/solar-yield-sites.json from PVWatts, the solar calculator of the U.S. National Laboratory of the Rockies.
// Run: node scripts/build-solar-yield.mjs
// DEMO_KEY permits only a few requests each hour. Set PVWATTS_API_KEY for more, or run the script again later:
// it keeps the sites that it already has. Delete the file to get all sites again.
import { readFile, writeFile } from "node:fs/promises";

const SITES = {
  Seattle: [47.61, -122.33], Portland: [45.52, -122.68], "San Francisco": [37.77, -122.42], "Los Angeles": [34.05, -118.24],
  "Las Vegas": [36.17, -115.14], Phoenix: [33.45, -112.07], Boise: [43.62, -116.2], "Salt Lake City": [40.76, -111.89],
  Billings: [45.78, -108.5], Denver: [39.74, -104.99], Albuquerque: [35.08, -106.65], Bismarck: [46.81, -100.78],
  Omaha: [41.26, -95.93], Dallas: [32.78, -96.8], Houston: [29.76, -95.37], Minneapolis: [44.98, -93.27],
  "Kansas City": [39.1, -94.58], Chicago: [41.88, -87.63], Nashville: [36.16, -86.78], Atlanta: [33.75, -84.39],
  Miami: [25.76, -80.19], Pittsburgh: [40.44, -79.99], Charlotte: [35.23, -80.84], "New York": [40.71, -74.01],
  Boston: [42.36, -71.06], Anchorage: [61.22, -149.9], Honolulu: [21.31, -157.86],
};

const file = new URL("../src/lib/solar-yield-sites.json", import.meta.url);
const sites = JSON.parse(await readFile(file, "utf8").catch(() => "[]"));

for (const [name, [lat, lng]] of Object.entries(SITES)) {
  if (sites.some((site) => site.name === name)) {
    continue;
  }
  const query = new URLSearchParams({
    api_key: process.env.PVWATTS_API_KEY ?? "DEMO_KEY",
    lat, lon: lng,
    system_capacity: 1, // kW, so the answer is kWh each year for each kW
    azimuth: 180, tilt: 10, array_type: 1, module_type: 0, losses: 14, // fixed panels on a flat roof, usual losses
  });
  const response = await fetch(`https://developer.nlr.gov/api/pvwatts/v8.json?${query}`);
  if (!response.ok) {
    throw new Error(`PVWatts gave status ${response.status} for ${name}`);
  }
  const { outputs } = await response.json();
  sites.push({ name, lat, lng, kwhPerKw: Math.round(outputs.ac_annual) });
  await writeFile(file, `[\n${sites.map((site) => `  ${JSON.stringify(site)}`).join(",\n")}\n]\n`);
}
