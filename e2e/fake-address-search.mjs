// Answers each search with one building, in the format of Photon.
import { createServer } from "node:http";

const building = {
  type: "Feature",
  geometry: { type: "Point", coordinates: [-87.6359, 41.8789] },
  properties: {
    osm_type: "W",
    osm_id: 1,
    osm_value: "office",
    name: "Test Tower",
    housenumber: "100",
    street: "Example Street",
    city: "Chicago",
    state: "Illinois",
    postcode: "60606",
    countrycode: "US",
  },
};

createServer((_request, response) => {
  response.setHeader("Content-Type", "application/json");
  response.end(JSON.stringify({ type: "FeatureCollection", features: [building] }));
}).listen(Number(process.env.PORT), "127.0.0.1");
