import { NextResponse } from "next/server";

import { createGeocoder } from "@/lib/geocoder";

const MAX_QUERY_LENGTH = 200;

const search = createGeocoder({
  photonUrl: process.env.PHOTON_URL || "https://photon.komoot.io/api",
  nominatimUrl:
    process.env.NOMINATIM_URL === "off"
      ? ""
      : process.env.NOMINATIM_URL || "https://nominatim.openstreetmap.org/search",
  userAgent: process.env.GEOCODER_USER_AGENT || "Architec/1.0 (energy audit web app)",
});

export async function GET(request: Request) {
  const { searchParams } = new URL(request.url);
  const query = searchParams.get("query")?.trim();

  if (!query) {
    return NextResponse.json({ error: "Type an address or a building name." }, { status: 400 });
  }
  if (query.length > MAX_QUERY_LENGTH) {
    return NextResponse.json({ error: "This address is too long. Type a shorter one." }, { status: 400 });
  }

  try {
    return NextResponse.json({ features: await search(query, searchParams.get("submitted") === "1") });
  } catch {
    return NextResponse.json(
      { error: "The address search is not available now. Wait one minute, then try again." },
      { status: 503 },
    );
  }
}
