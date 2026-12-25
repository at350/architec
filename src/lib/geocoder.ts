export type LocationFeature = {
  id: string;
  name: string;
  full_address: string;
  place_formatted: string;
  feature_type: string;
  center: [number, number];
};

type PhotonFeature = {
  geometry?: { coordinates?: number[] };
  properties?: {
    osm_type?: string;
    osm_id?: number;
    osm_value?: string;
    type?: string;
    name?: string;
    housenumber?: string;
    street?: string;
    city?: string;
    state?: string;
    postcode?: string;
    countrycode?: string;
  };
};

type NominatimResult = {
  place_id: number;
  lat: string;
  lon: string;
  type?: string;
  name?: string;
  display_name?: string;
};

export type GeocoderSettings = {
  photonUrl: string;
  /** Empty: do not use Nominatim. */
  nominatimUrl: string;
  userAgent: string;
};

const RESULT_LIMIT = 8;
const REQUEST_TIMEOUT_MS = 6_000;
const CACHE_LIFETIME_MS = 24 * 60 * 60 * 1000;
const CACHE_LIMIT = 500;
// The Nominatim policy permits one request each second for the full site.
const NOMINATIM_INTERVAL_MS = 1_100;
const NOMINATIM_MAX_WAIT_MS = 4_000;
// After a Photon failure, do not make each visitor wait for it again.
const PHOTON_PAUSE_MS = 60_000;

export class GeocoderUnavailableError extends Error {}

function isPoint(center: number[] | undefined): center is [number, number] {
  return center !== undefined && center.length >= 2 && center.slice(0, 2).every(Number.isFinite);
}

function readableType(value: string | undefined, fallback: string | undefined) {
  const type = !value || value === "yes" ? fallback : value;
  return (type || "building").replaceAll("_", " ");
}

export function parsePhoton(data: { features?: PhotonFeature[] }): LocationFeature[] {
  return (data.features ?? []).flatMap((feature) => {
    const place = feature.properties ?? {};
    const center = feature.geometry?.coordinates;
    // Benchmarks and weather are for the United States only.
    if (!isPoint(center) || (place.countrycode && place.countrycode.toUpperCase() !== "US")) {
      return [];
    }
    const street = [place.housenumber, place.street].filter(Boolean).join(" ");
    const region = [place.state, place.postcode].filter(Boolean).join(" ");
    const area = [place.city, region].filter(Boolean).join(", ");
    const name = place.name || street || area;
    if (!name) {
      return [];
    }
    return [
      {
        id: `${place.osm_type ?? ""}${place.osm_id ?? `${center[0]},${center[1]}`}`,
        name,
        full_address: [...new Set([place.name, street, place.city, region].filter(Boolean))].join(", "),
        place_formatted: area,
        feature_type: readableType(place.osm_value, place.type),
        center: [center[0], center[1]],
      },
    ];
  });
}

export function parseNominatim(data: NominatimResult[]): LocationFeature[] {
  return data.flatMap((result) => {
    const center = [Number(result.lon), Number(result.lat)];
    const address = result.display_name || result.name;
    if (!isPoint(center) || !address) {
      return [];
    }
    return [
      {
        id: `nominatim-${result.place_id}`,
        name: result.name || address.split(",")[0],
        full_address: address,
        place_formatted: address.split(",").slice(1).join(",").trim(),
        feature_type: readableType(result.type, undefined),
        center,
      },
    ];
  });
}

export function createGeocoder(
  settings: GeocoderSettings,
  { fetcher = fetch, now = Date.now, wait = (ms: number) => new Promise<void>((done) => setTimeout(done, ms)) } = {},
) {
  const cache = new Map<string, { expires: number; features: LocationFeature[] }>();
  let nextNominatimTime = 0;
  let photonPauseEnd = 0;

  async function getJson(url: URL) {
    const response = await fetcher(url, {
      cache: "no-store",
      headers: { "User-Agent": settings.userAgent, Accept: "application/json" },
      signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
    });
    if (!response.ok) {
      throw new Error(`${url.host} returned status ${response.status}`);
    }
    return response.json();
  }

  /** Gives the saved answer to a repeated search. Does not save an empty answer or an error. */
  async function cached(key: string, load: () => Promise<LocationFeature[]>) {
    const saved = cache.get(key);
    if (saved && saved.expires > now()) {
      return saved.features;
    }
    cache.delete(key);
    const features = await load();
    if (features.length > 0) {
      if (cache.size >= CACHE_LIMIT) {
        cache.delete(cache.keys().next().value!);
      }
      cache.set(key, { expires: now() + CACHE_LIFETIME_MS, features });
    }
    return features;
  }

  async function searchPhoton(query: string) {
    if (now() < photonPauseEnd) {
      throw new Error("Photon failed less than one minute ago");
    }
    const url = new URL(settings.photonUrl);
    url.searchParams.set("q", query);
    url.searchParams.set("limit", String(RESULT_LIMIT));
    url.searchParams.set("lang", "en");
    url.searchParams.set("countrycode", "US");
    try {
      return parsePhoton(await getJson(url));
    } catch (error) {
      console.error("Photon address search failed:", error);
      photonPauseEnd = now() + PHOTON_PAUSE_MS;
      throw error;
    }
  }

  async function searchNominatim(query: string) {
    const start = Math.max(now(), nextNominatimTime);
    const delay = start - now();
    if (delay > NOMINATIM_MAX_WAIT_MS) {
      throw new Error("Too many Nominatim searches at the same time");
    }
    nextNominatimTime = start + NOMINATIM_INTERVAL_MS;
    if (delay > 0) {
      await wait(delay);
    }
    const url = new URL(settings.nominatimUrl);
    url.searchParams.set("format", "jsonv2");
    url.searchParams.set("limit", String(RESULT_LIMIT));
    url.searchParams.set("countrycodes", "us");
    url.searchParams.set("q", query);
    return parseNominatim(await getJson(url));
  }

  /**
   * `submitted` is true only when the visitor pushed the search button. Nominatim does not permit
   * searches while the visitor types, so without it only Photon is used.
   */
  return async function search(query: string, submitted: boolean): Promise<LocationFeature[]> {
    const key = query.trim().toLowerCase().replace(/\s+/g, " ");
    let failure: unknown = null;

    try {
      const features = await cached(`photon:${key}`, () => searchPhoton(query));
      if (features.length > 0) {
        return features;
      }
    } catch (error) {
      failure = error;
    }

    if (submitted && settings.nominatimUrl) {
      try {
        return await cached(`nominatim:${key}`, () => searchNominatim(query));
      } catch (error) {
        console.error("Nominatim address search failed:", error);
        failure ??= error;
      }
    }

    if (failure) {
      throw new GeocoderUnavailableError("No address search service answered", { cause: failure });
    }
    return [];
  };
}
