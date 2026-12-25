import assert from "node:assert/strict";
import { test } from "node:test";

import { estimateSolarYield, SOLAR_SITES } from "./solar-yield.ts";

test("gives the PVWatts value at each site", () => {
  for (const site of SOLAR_SITES) {
    assert.ok(Math.abs(estimateSolarYield(site.lat, site.lng) - site.kwhPerKw) < 1, site.name);
  }
});

test("gives Miami more solar energy than Seattle", () => {
  assert.ok(estimateSolarYield(25.8, -80.2) > 1.3 * estimateSolarYield(47.6, -122.3));
});

test("stays near PVWatts between the sites", () => {
  // Calculate each mainland site from the other sites.
  for (const site of SOLAR_SITES.filter((item) => item.name !== "Anchorage" && item.name !== "Honolulu")) {
    const others = SOLAR_SITES.filter((item) => item !== site);
    const error = estimateSolarYield(site.lat, site.lng, others) / site.kwhPerKw - 1;
    assert.ok(Math.abs(error) < 0.2, `${site.name}: ${(error * 100).toFixed(0)}%`);
  }
});
