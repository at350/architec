import { setWorkerUrl, type Map as MapLibreMap } from "maplibre-gl";

// MapLibre finds its worker next to its own file, and a bundler moves that file. Give the address directly.
setWorkerUrl(new URL("maplibre-gl/dist/maplibre-gl-worker.mjs", import.meta.url).toString());

/** Map styles. Any MapLibre style with OpenMapTiles data works, for example one that you host. */
export const MAP_STYLE_LIGHT =
  process.env.NEXT_PUBLIC_MAP_STYLE_LIGHT || "https://tiles.openfreemap.org/styles/positron";
export const MAP_STYLE_DARK =
  process.env.NEXT_PUBLIC_MAP_STYLE_DARK || "https://tiles.openfreemap.org/styles/dark";

const BUILDING_SOURCE_LAYER = "building";

/**
 * Finds the source that holds the building shapes, and hides the 3D buildings of the style itself,
 * so that they do not overlap the ones that the app draws.
 */
export function takeOverBuildings(map: MapLibreMap): string | null {
  let source: string | null = null;
  for (const layer of map.getStyle().layers) {
    if (!("source-layer" in layer) || layer["source-layer"] !== BUILDING_SOURCE_LAYER) {
      continue;
    }
    source ??= layer.source;
    if (layer.type === "fill-extrusion") {
      map.setLayoutProperty(layer.id, "visibility", "none");
    }
  }
  return source;
}
