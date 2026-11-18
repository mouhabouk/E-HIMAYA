import type { Map as MlMap } from "maplibre-gl";
import type { BasemapMode, TileSource } from "./basemap";

/**
 * The background of any MapLibre map of the dashboard (phase R; one control on every map, Yamen 2026-11-17): the
 * street map of its style, or the satellite imagery (with the place names in the hybrid view) drawn under every layer
 * of the application. The style's own layers (vector or raster tiles) are hidden under the imagery; the application's
 * layers (GeoJSON sources) and the background colour stay as they are.
 */

export const BASEMAP_SOURCE = "ehimaya-basemap";
export const LABEL_SOURCE = "ehimaya-basemap-labels";
const OWN = new Set([BASEMAP_SOURCE, LABEL_SOURCE]);

export interface Background {
  mode: BasemapMode;
  satellite: TileSource;
  labels: TileSource;
}

/** A layer of the base style: drawn from tiles (not from a GeoJSON source of the application), not ours. */
function isBaseLayer(map: MlMap, layer: { id: string; type: string; source?: unknown }): boolean {
  if (OWN.has(layer.id) || layer.type === "background" || typeof layer.source !== "string") return false;
  const source = map.getSource(layer.source);
  return source !== undefined && source.type !== "geojson" && source.type !== "image" && source.type !== "video";
}

function ensureRaster(map: MlMap, id: string, spec: TileSource): void {
  const existing = map.getSource(id) as { tiles?: string[] } | undefined;
  if (existing && JSON.stringify(existing.tiles) !== JSON.stringify(spec.tiles)) {
    if (map.getLayer(id)) map.removeLayer(id);
    map.removeSource(id);
  }
  if (!map.getSource(id)) {
    map.addSource(id, { type: "raster", tiles: spec.tiles, tileSize: 256, maxzoom: spec.max_zoom, attribution: spec.attribution });
  }
  if (!map.getLayer(id)) {
    // Under the application's first layer: the imagery, then the names, then everything the page draws.
    const layers = map.getStyle().layers;
    const firstApp = layers.find((l) => !OWN.has(l.id) && l.type !== "background" && !isBaseLayer(map, l));
    map.addLayer({ id, type: "raster", source: id }, firstApp?.id);
  }
}

/** Shows the background on `map` (a style that has loaded). `null` (or the "map" mode) is the street map. */
export function applyBackground(map: MlMap, background: Background | null): void {
  const mode = background?.mode ?? "map";
  if (mode === "map" && !map.getSource(BASEMAP_SOURCE)) return;
  if (background && mode !== "map") {
    ensureRaster(map, BASEMAP_SOURCE, background.satellite);
    if (mode === "hybrid") ensureRaster(map, LABEL_SOURCE, background.labels);
  }
  const show = (id: string, on: boolean) => {
    if (map.getLayer(id)) map.setLayoutProperty(id, "visibility", on ? "visible" : "none");
  };
  for (const layer of map.getStyle().layers) {
    if (isBaseLayer(map, layer)) show(layer.id, mode === "map");
  }
  show(BASEMAP_SOURCE, mode !== "map");
  show(LABEL_SOURCE, mode === "hybrid");
}
