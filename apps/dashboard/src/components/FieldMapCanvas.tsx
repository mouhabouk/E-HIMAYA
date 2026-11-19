// OS25: the canvas of the shared intervention field map. The drawings in their symbol's colour (an area filled, a line,
// a point), the drawing in progress, the measure, and the layers drawn with them (vehicles, roll-call teams, dangerous
// addresses, hot-zone alerts). Every element is also listed in text beside the map (the panel), so nothing is known
// from the picture alone.
import type { GeoJSONSource, Map as MlMap } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { useEffect, useRef, useState } from "react";
import type { BBox } from "../lib/filters";
import type { FieldGeometry, Position } from "../lib/fieldDrawing";
import { maplibregl } from "../lib/maplibre";
import { mapStyle } from "../lib/mapStyle";
import { MapControls } from "./MapControls";

export interface CanvasShape {
  id: string;
  geometry: FieldGeometry;
  colour: string;
  /** A softer outline (warm zone, perimeter) or a dashed draft. */
  dashed?: boolean;
  /** «vehicle», «team», «warning», «alert», «measure», «draft» or a drawing. */
  role?: "drawing" | "draft" | "vehicle" | "team" | "warning" | "alert" | "measure";
  selected?: boolean;
}

interface FieldMapCanvasProps {
  shapes: readonly CanvasShape[];
  bounds: BBox;
  ariaLabel: string;
  styleUrl: string | null;
  /** Called with the clicked position while drawing or measuring; omit to look only. */
  onPick?: (lon: number, lat: number) => void;
  /** A closed intervention: the map is shown greyed (frozen). */
  frozen?: boolean;
  className?: string;
}

const SOURCE = "field-map";

interface Feature {
  type: "Feature";
  geometry: FieldGeometry | { type: "Point"; coordinates: Position };
  properties: Record<string, string | number | boolean>;
}

function data(shapes: readonly CanvasShape[]): { type: "FeatureCollection"; features: Feature[] } {
  const features: Feature[] = [];
  for (const s of shapes) {
    const props = {
      id: s.id,
      colour: s.colour,
      dashed: Boolean(s.dashed),
      role: s.role ?? "drawing",
      selected: Boolean(s.selected),
    };
    features.push({ type: "Feature", geometry: s.geometry, properties: props });
    // The vertices of the drawing in progress and of the measure, so each click shows.
    if ((s.role === "draft" || s.role === "measure") && s.geometry.type !== "Point") {
      const pts = s.geometry.type === "LineString" ? s.geometry.coordinates : (s.geometry.coordinates[0] ?? []);
      for (const p of pts) features.push({ type: "Feature", geometry: { type: "Point", coordinates: p }, properties: props });
    }
  }
  return { type: "FeatureCollection", features };
}

export function FieldMapCanvas({ shapes, bounds, ariaLabel, styleUrl, onPick, frozen, className }: FieldMapCanvasProps) {
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MlMap | null>(null);
  const [mapObj, setMapObj] = useState<MlMap | null>(null);
  const loaded = useRef(false);
  const latest = useRef({ shapes, onPick });
  useEffect(() => {
    latest.current = { shapes, onPick };
  });

  useEffect(() => {
    if (!container.current) return;
    const map = new maplibregl.Map({
      container: container.current,
      style: mapStyle(styleUrl),
      bounds: [bounds[0], bounds[1], bounds[2], bounds[3]],
      fitBoundsOptions: { padding: 24, maxZoom: 17 },
      attributionControl: { compact: true },
    });
    map.doubleClickZoom.disable();
    map.on("load", () => {
      map.addSource(SOURCE, { type: "geojson", data: data(latest.current.shapes) as never });
      map.addLayer({
        id: `${SOURCE}-fill`,
        type: "fill",
        source: SOURCE,
        filter: ["==", ["geometry-type"], "Polygon"],
        paint: { "fill-color": ["get", "colour"], "fill-opacity": ["case", ["get", "selected"], 0.38, 0.2] },
      });
      map.addLayer({
        id: `${SOURCE}-line`,
        type: "line",
        source: SOURCE,
        filter: ["all", ["any", ["==", ["geometry-type"], "Polygon"], ["==", ["geometry-type"], "LineString"]], ["!", ["get", "dashed"]]],
        paint: { "line-color": ["get", "colour"], "line-width": ["case", ["get", "selected"], 4, 2.5] },
      });
      map.addLayer({
        id: `${SOURCE}-dashed`,
        type: "line",
        source: SOURCE,
        filter: ["all", ["any", ["==", ["geometry-type"], "Polygon"], ["==", ["geometry-type"], "LineString"]], ["get", "dashed"]],
        paint: { "line-color": ["get", "colour"], "line-width": 2.5, "line-dasharray": [2, 1.5] },
      });
      map.addLayer({
        id: `${SOURCE}-points`,
        type: "circle",
        source: SOURCE,
        filter: ["==", ["geometry-type"], "Point"],
        paint: {
          "circle-radius": [
            "match",
            ["get", "role"],
            "draft",
            4,
            "measure",
            4,
            "alert",
            11,
            "vehicle",
            7,
            "team",
            7,
            8,
          ],
          "circle-color": ["match", ["get", "role"], "draft", "#ffffff", "measure", "#ffffff", ["get", "colour"]],
          "circle-stroke-color": ["match", ["get", "role"], "draft", ["get", "colour"], "measure", ["get", "colour"], "#ffffff"],
          "circle-stroke-width": ["case", ["get", "selected"], 4, 2],
        },
      });
      loaded.current = true;
    });
    map.on("click", (e) => latest.current.onPick?.(e.lngLat.lng, e.lngLat.lat));
    mapRef.current = map;
    setMapObj(map);
    return () => {
      loaded.current = false;
      map.remove();
      mapRef.current = null;
      setMapObj(null);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the map is created once per mount
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const apply = () => void map.getSource<GeoJSONSource>(SOURCE)?.setData(data(shapes));
    if (loaded.current) apply();
    else map.once("load", apply);
  }, [shapes]);

  useEffect(() => {
    const canvas = mapRef.current?.getCanvas();
    if (canvas) canvas.style.cursor = onPick ? "crosshair" : "";
  }, [onPick]);

  return (
    <div
      ref={container}
      className={`${className ?? "map map--incident"}${frozen ? " map--frozen" : ""}`}
      role="region"
      aria-label={ariaLabel}
    >
      <MapControls
        map={mapObj}
        onHome={() => mapObj?.fitBounds([bounds[0], bounds[1], bounds[2], bounds[3]], { padding: 24, maxZoom: 17 })}
      />
    </div>
  );
}
