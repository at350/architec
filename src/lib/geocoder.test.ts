import assert from "node:assert/strict";
import { test } from "node:test";

import { createGeocoder, GeocoderUnavailableError, parsePhoton } from "./geocoder.ts";

const settings = {
  photonUrl: "https://photon.test/api",
  nominatimUrl: "https://nominatim.test/search",
  userAgent: "Architec test",
};
const tech = {
  geometry: { coordinates: [-87.676, 42.058] },
  properties: {
    osm_type: "W",
    osm_id: 7,
    osm_value: "yes",
    type: "house",
    name: "Technological Institute",
    housenumber: "2145",
    street: "Sheridan Road",
    city: "Evanston",
    state: "Illinois",
    postcode: "60208",
    countrycode: "US",
  },
};
const nominatimAnswer = [{ place_id: 1, lat: "42.058", lon: "-87.676", display_name: "Tech, Evanston, Illinois" }];

function setup(answers: { photon?: unknown; nominatim?: unknown }, overrides = {}) {
  const requests: { host: string; headers: Record<string, string> }[] = [];
  const waits: number[] = [];
  const clock = { time: 0 };
  const fetcher = (async (url: URL, init: { headers: Record<string, string> }) => {
    requests.push({ host: url.host, headers: init.headers });
    const answer = url.host.startsWith("photon") ? answers.photon : answers.nominatim;
    return answer === undefined ? new Response("", { status: 503 }) : Response.json(answer);
  }) as unknown as typeof fetch;
  const search = createGeocoder(
    { ...settings, ...overrides },
    { fetcher, now: () => clock.time, wait: async (ms) => void waits.push(ms) },
  );
  return { search, requests, waits, clock };
}

test("makes a full address with the state from a Photon result", () => {
  assert.deepEqual(parsePhoton({ features: [tech] }), [
    {
      id: "W7",
      name: "Technological Institute",
      full_address: "Technological Institute, 2145 Sheridan Road, Evanston, Illinois 60208",
      place_formatted: "Evanston, Illinois 60208",
      feature_type: "house",
      center: [-87.676, 42.058],
    },
  ]);
});

test("removes results that have no position or are not in the United States", () => {
  const berlin = { ...tech, properties: { ...tech.properties, countrycode: "DE" } };
  assert.deepEqual(parsePhoton({ features: [berlin, { properties: tech.properties }] }), []);
});

test("does not use Nominatim while the visitor types", async () => {
  const { search, requests } = setup({ photon: { features: [] }, nominatim: nominatimAnswer });
  assert.deepEqual(await search("tech", false), []);
  assert.deepEqual(requests.map((request) => request.host), ["photon.test"]);
});

test("uses Nominatim after the button when Photon fails, and names the app", async () => {
  const { search, requests } = setup({ nominatim: nominatimAnswer });
  assert.equal((await search("tech", true))[0].full_address, "Tech, Evanston, Illinois");
  assert.equal(requests[1].host, "nominatim.test");
  assert.equal(requests[1].headers["User-Agent"], "Architec test");
});

test("sends a repeated search only once each day", async () => {
  const { search, requests, clock } = setup({ photon: { features: [tech] } });
  await search("Tech  Institute", true);
  await search("tech institute", false);
  assert.equal(requests.length, 1);
  clock.time += 25 * 60 * 60 * 1000;
  await search("tech institute", false);
  assert.equal(requests.length, 2);
});

test("sends a maximum of one Nominatim search each second, and refuses a long queue", async () => {
  const { search, waits } = setup({ photon: { features: [] }, nominatim: nominatimAnswer });
  await Promise.all(["a", "b", "c", "d"].map((query) => search(query, true)));
  assert.deepEqual(waits, [1100, 2200, 3300]);
  await assert.rejects(search("e", true), GeocoderUnavailableError);
});

test("does not try Photon again for one minute after it fails", async () => {
  const { search, requests, clock } = setup({ nominatim: nominatimAnswer });
  await search("a", true);
  await search("b", true);
  assert.deepEqual(requests.map((request) => request.host), ["photon.test", "nominatim.test", "nominatim.test"]);
  clock.time += 60_000;
  await search("c", true);
  assert.equal(requests[3].host, "photon.test");
});

test("reports an error when no service answers, also with Nominatim off", async () => {
  await assert.rejects(setup({}).search("tech", true), GeocoderUnavailableError);
  const { search, requests } = setup({}, { nominatimUrl: "" });
  await assert.rejects(search("tech", true), GeocoderUnavailableError);
  assert.equal(requests.length, 1);
});
