// OS25 (Yamen 2026-11-19, additions/41-field-map): the shared intervention field map. One map per intervention on
// which the field commander, the team leaders and the head of the regional room draw the civil-protection symbols the
// system administrator lists; seen live in the incident file, on the field app, on the big screen and as the layer
// «خرائط التدخلات الجارية» of the interactive map. Frozen with the intervention (the closed-record rule).
import { useQuery } from "@tanstack/react-query";
import type { Feature } from "geojson";
import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import type { MapPoi } from "../components/MapView";
import { useServices } from "../context/services";
import type { ApiClient } from "./api";
import { fetchExport, type ExportFormat } from "./exports";
import type { FieldPoint, FieldVehicle, ParTeamPosition } from "./fieldMap";
import type { Download } from "./layersApi";

const F = "/api/v1/staff/field-drawings";

export type SymbolShape = "point" | "line" | "area";

export interface FieldSymbol {
  key: string;
  name_ar: string;
  name_fr: string;
  name_en: string;
  colour: string;
  shape: SymbolShape;
  counted: boolean;
  hot: boolean;
  position: number;
  active: boolean;
}

export type Position = [number, number];
export type FieldGeometry =
  | { type: "Point"; coordinates: Position }
  | { type: "LineString"; coordinates: Position[] }
  | { type: "Polygon"; coordinates: Position[][] };

export interface FieldDrawing {
  id: string;
  client_uid: string;
  incident_id: string;
  symbol: string;
  geometry: FieldGeometry;
  text: string | null;
  count: number | null;
  by_kind: "room" | "crew";
  by_name: string | null;
  drawn_at: string;
  created_at: string;
  updated_at: string;
  late: boolean;
  aw_marker_id: string | null;
  version: number;
  mine: boolean;
  length_m: number | null;
  area_m2: number | null;
  perimeter_m: number | null;
}

export interface HotZoneAlert {
  assignment_id: string;
  resource_id: string | null;
  label: string;
  zone_id: string;
  zone_text: string | null;
  at: string;
  location: FieldPoint;
  mine: boolean;
}

export interface FieldWarning {
  marker_id: string;
  category: string;
  category_name: string;
  address: string;
  description: string;
  location: FieldPoint;
  distance_m: number;
  critical: boolean;
  personal: boolean;
  inside: string | null;
}

export interface FieldMap {
  incident: {
    id: string;
    title: string | null;
    category: string;
    status: string;
    gouvernorat_code: number | null;
    centroid: FieldPoint | null;
    closed_at: string | null;
    frozen: boolean;
  };
  symbols: FieldSymbol[];
  drawings: FieldDrawing[];
  alerts: HotZoneAlert[];
  warnings: FieldWarning[];
  vehicles: FieldVehicle[] | null;
  teams: ParTeamPosition[] | null;
  can_draw: boolean;
  can_propose: boolean;
  at: string;
}

export interface FieldEvent {
  id: number;
  drawing_id: string;
  at: string;
  kind: "add" | "edit" | "delete";
  symbol: string;
  geometry: FieldGeometry | null;
  text: string | null;
  count: number | null;
  by_name: string | null;
}

export interface DrawingIn {
  client_uid: string;
  symbol: string;
  geometry: FieldGeometry;
  text?: string | null;
  count?: number | null;
  drawn_at?: string;
}

export interface FieldLayer {
  items: { incident_id: string; incident_title: string | null; gouvernorat_code: number | null; drawing: FieldDrawing }[];
  symbols: FieldSymbol[];
}

export const fieldDrawingKeys = {
  all: ["field-drawing"] as const,
  map: (incidentId: string) => ["field-drawing", "incident", incidentId] as const,
  history: (incidentId: string) => ["field-drawing", "history", incidentId] as const,
  layer: ["field-drawing", "layer"] as const,
  symbols: ["field-drawing", "symbols"] as const,
};

export function fieldDrawingApi(api: ApiClient) {
  return {
    fieldDrawingMap: (incidentId: string, signal?: AbortSignal) =>
      api.request<FieldMap>(`${F}/incidents/${encodeURIComponent(incidentId)}`, { signal }),
    fieldDrawingHistory: (incidentId: string, signal?: AbortSignal) =>
      api.request<FieldEvent[]>(`${F}/incidents/${encodeURIComponent(incidentId)}/history`, { signal }),
    fieldDrawingLayer: (signal?: AbortSignal) => api.request<FieldLayer>(`${F}/map`, { signal }),
    addFieldDrawing: (incidentId: string, body: DrawingIn) =>
      api.request<FieldDrawing>(`${F}/incidents/${encodeURIComponent(incidentId)}/drawings`, { method: "POST", body }),
    editFieldDrawing: (id: string, body: { text?: string | null; count?: number | null; version: number }) =>
      api.request<FieldDrawing>(`${F}/drawings/${encodeURIComponent(id)}`, { method: "PATCH", body }),
    deleteFieldDrawing: (id: string) =>
      api.request<null>(`${F}/drawings/${encodeURIComponent(id)}`, { method: "DELETE" }),
    proposeFieldWarning: (id: string, body: { category: string; description: string }) =>
      api.request<FieldDrawing>(`${F}/drawings/${encodeURIComponent(id)}/address-warning`, { method: "POST", body }),
    exportFieldDrawings: (incidentId: string, format: ExportFormat): Promise<Download> =>
      fetchExport(api, `${F}/incidents/${encodeURIComponent(incidentId)}/export`, format, `field-map-${incidentId}`),
  };
}

// ---------------------------------------------------------------- names and measures

export function symbolName(s: FieldSymbol | undefined, lang: string): string {
  if (!s) return "";
  return lang === "fr" ? s.name_fr : lang === "en" ? s.name_en : s.name_ar;
}

const R = 6_371_008.8;
const rad = (d: number) => (d * Math.PI) / 180;

/** The great-circle distance in metres between two [lon, lat] positions. */
export function distanceM(a: Position, b: Position): number {
  const [lon1, lat1] = a;
  const [lon2, lat2] = b;
  const h =
    Math.sin(rad(lat2 - lat1) / 2) ** 2 + Math.cos(rad(lat1)) * Math.cos(rad(lat2)) * Math.sin(rad(lon2 - lon1) / 2) ** 2;
  return 2 * R * Math.asin(Math.min(1, Math.sqrt(h)));
}

/** The initial bearing from a to b in degrees (0 = north, clockwise). */
export function bearingDeg(a: Position, b: Position): number {
  const [lon1, lat1] = a;
  const [lon2, lat2] = b;
  const y = Math.sin(rad(lon2 - lon1)) * Math.cos(rad(lat2));
  const x = Math.cos(rad(lat1)) * Math.sin(rad(lat2)) - Math.sin(rad(lat1)) * Math.cos(rad(lat2)) * Math.cos(rad(lon2 - lon1));
  return ((Math.atan2(y, x) * 180) / Math.PI + 360) % 360;
}

const COMPASS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"] as const;
export type Compass = (typeof COMPASS)[number];

/** The compass point of a bearing (eight of them). */
export function compass(bearing: number): Compass {
  return COMPASS[Math.round(bearing / 45) % 8] ?? "N";
}

/** Minutes on foot at 5 km/h (an approximation shown as such). */
export function walkMinutes(metres: number): number {
  return Math.max(1, Math.round(metres / (5000 / 60)));
}

/** The length of a path in metres. */
export function pathM(points: readonly Position[]): number {
  let m = 0;
  for (let i = 1; i < points.length; i += 1) m += distanceM(points[i - 1] as Position, points[i] as Position);
  return m;
}

/** The area of a ring in square metres (spherical excess; enough for a scene of a few kilometres). */
export function areaM2(ring: readonly Position[]): number {
  if (ring.length < 3) return 0;
  let sum = 0;
  for (let i = 0; i < ring.length; i += 1) {
    const [lon1, lat1] = ring[i] as Position;
    const [lon2, lat2] = ring[(i + 1) % ring.length] as Position;
    sum += rad(lon2 - lon1) * (2 + Math.sin(rad(lat1)) + Math.sin(rad(lat2)));
  }
  return Math.abs((sum * R * R) / 2);
}

/** The geometry of a symbol from the clicked vertices, or null while there are not enough of them. */
export function geometryOf(shape: SymbolShape, vertices: readonly Position[]): FieldGeometry | null {
  if (shape === "point") return vertices[0] ? { type: "Point", coordinates: vertices[0] } : null;
  if (shape === "line") return vertices.length >= 2 ? { type: "LineString", coordinates: [...vertices] } : null;
  if (vertices.length < 3) return null;
  const first = vertices[0] as Position;
  return { type: "Polygon", coordinates: [[...vertices, first]] };
}

/** A position of the drawing to anchor its label or its marker: the point, the middle of a line, a ring's centre. */
export function anchorOf(g: FieldGeometry): Position {
  if (g.type === "Point") return g.coordinates;
  const pts = g.type === "LineString" ? g.coordinates : (g.coordinates[0] ?? []).slice(0, -1);
  if (g.type === "LineString") return pts[Math.floor(pts.length / 2)] ?? [0, 0];
  const lon = pts.reduce((s, p) => s + p[0], 0) / Math.max(1, pts.length);
  const lat = pts.reduce((s, p) => s + p[1], 0) / Math.max(1, pts.length);
  return [lon, lat];
}

/** The map as it stood at `at`, from the history (the replay). */
export function replayAt(events: readonly FieldEvent[], at: number): Map<string, FieldEvent> {
  const state = new Map<string, FieldEvent>();
  for (const e of events) {
    if (new Date(e.at).getTime() > at) break;
    if (e.kind === "delete") state.delete(e.drawing_id);
    else state.set(e.drawing_id, e);
  }
  return state;
}

export function newUid(): string {
  return typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : "10000000-1000-4000-8000-100000000000".replace(/[018]/g, (c) =>
        (Number(c) ^ (Math.floor(Math.random() * 256) & (15 >> (Number(c) / 4)))).toString(16),
      );
}

// ---------------------------------------------------------------- the layer of the interactive map

/** A pin (a map marker, from the Material icons) for every drawing on the layer «خرائط التدخلات الجارية». */
const PIN = "M12 2a7 7 0 0 0-7 7c0 5.25 7 13 7 13s7-7.75 7-13a7 7 0 0 0-7-7zm0 9.5A2.5 2.5 0 1 1 12 6.5a2.5 2.5 0 0 1 0 5z";

/**
 * The layer «خرائط التدخلات الجارية» of the interactive map: every drawing of the open interventions, the lines and
 * areas in their symbol's colour, one marker per drawing that opens the incident file at its field map.
 */
export function useFieldDrawingsLayer(enabled: boolean): { pois: MapPoi[]; shapes: Feature[]; isError: boolean } {
  const { api } = useServices();
  const { t, i18n } = useTranslation();
  const q = useQuery({
    queryKey: fieldDrawingKeys.layer,
    enabled,
    refetchInterval: 30_000,
    queryFn: ({ signal }) => api.fieldDrawingLayer(signal),
  });
  return useMemo(() => {
    if (!enabled || !q.data) return { pois: [], shapes: [], isError: q.isError };
    const symbols = new Map(q.data.symbols.map((s) => [s.key, s]));
    const pois: MapPoi[] = [];
    const shapes: Feature[] = [];
    for (const it of q.data.items) {
      const d = it.drawing;
      const s = symbols.get(d.symbol);
      const colour = s?.colour ?? "#5b6478";
      const [lon, lat] = anchorOf(d.geometry);
      const name = symbolName(s, i18n.language) || d.symbol;
      pois.push({
        id: `field-drawing-${d.id}`,
        lon,
        lat,
        kind: "place",
        title: d.count !== null ? `${name} (${d.count})` : name,
        subtitle: it.incident_title ?? t("fieldDrawing.layer.incident"),
        href: `/incidents/${encodeURIComponent(it.incident_id)}#field-map`,
        iconPath: PIN,
        colour,
        ...(d.text ? { details: [d.text] } : {}),
      });
      if (d.geometry.type !== "Point")
        shapes.push({ type: "Feature", geometry: d.geometry, properties: { colour, id: d.id } });
    }
    return { pois, shapes, isError: q.isError };
  }, [enabled, q.data, q.isError, t, i18n.language]);
}
