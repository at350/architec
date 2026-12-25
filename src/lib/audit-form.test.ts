import assert from "node:assert/strict";
import { test } from "node:test";

import type { BuildingInfo } from "./analysis.ts";
import { checkStep, parseWholeNumber } from "./audit-form.ts";

const building: BuildingInfo = {
  address: "100 Main St, Chicago, IL",
  lat: 41.9,
  lng: -87.6,
  buildingType: "office",
  squareFeet: 12000,
  yearBuilt: 1985,
  floors: 2,
  operatingHours: 60,
  hvacType: "packaged_rtu",
  lightingType: "led",
  hasRenovations: false,
  occupancy: 90,
};

test("a complete form has no message", () => {
  for (const step of [0, 1, 2, 3]) {
    assert.deepEqual(checkStep(building, step), { message: "", invalidFields: [] });
  }
});

test("the address step needs a selected building", () => {
  assert.deepEqual(checkStep({ ...building, address: " " }, 0).invalidFields, ["address"]);
});

test("the message names all empty fields", () => {
  const check = checkStep({ ...building, squareFeet: 0, floors: 0, occupancy: 0 }, 1);
  assert.equal(check.message, "Add the floor area, number of floors, and usual occupancy.");
  assert.deepEqual(check.invalidFields, ["squareFeet", "floors", "occupancy"]);
});

test("numbers that are not possible are refused", () => {
  const nextYear = new Date().getFullYear() + 1;
  assert.deepEqual(checkStep({ ...building, yearBuilt: nextYear }, 1).invalidFields, ["yearBuilt"]);
  assert.match(checkStep({ ...building, yearBuilt: 1500 }, 1).message, /must be from 1800 to \d{4}\.$/);
  assert.equal(checkStep({ ...building, squareFeet: -500 }, 1).message, "The floor area must be from 100 to 20,000,000.");
  assert.equal(checkStep({ ...building, operatingHours: 200 }, 1).message, "The opening hours must be from 1 to 168.");
});

test("typed text becomes a whole number", () => {
  assert.equal(parseWholeNumber("12000.5"), 12001);
  assert.equal(parseWholeNumber("-500"), -500);
  assert.equal(parseWholeNumber(""), 0);
  assert.equal(parseWholeNumber("abc"), 0);
});
