import type { ApiClient } from "./api";
import type { ExportFormat } from "./exports";

/**
 * FS1 (Yamen 2026-11-16, additions/29-field-survey): the field survey, the system administrator's screen. Survey layers
 * and their kinds (merge distance, card fields), who surveys them, the survey map, the conflicts and duplicates, the
 * proposal, the integrity check and registering on the interactive map (shown or hidden). A layer may be lent to a
 * mapping team; registering, showing and hiding stay the administrator's. The whole idea is the axis
 * `idea.field_survey` of the permissions page.
 */

export const FIELD_TYPES = [
  "text",
  "number",
  "list",
  "stars",
  "yesno",
  "photo",
  "phone",
] as const;
export type FieldType = (typeof FIELD_TYPES)[number];
/** The palette and icons of the map layers (a survey layer is registered as one). */
export const PALETTE = [
  "#C62828", "#AD1457", "#6A1B9A", "#283593", "#1565C0", "#00695C", "#2E7D32", "#5D4037", "#37474F", "#BF360C",
] as const; // prettier-ignore
export const LAYER_ICONS = [
  "pin", "hospital", "clinic", "pharmacy", "police", "guard", "civil_protection", "shelter", "school", "factory",
  "water", "fuel",
] as const; // prettier-ignore
export const AUDIENCES = [
  "room",
  "command",
  "field",
  "support",
  "citizen",
] as const;
export type Audience = (typeof AUDIENCES)[number];

export interface FieldDef {
  key: string;
  label: string;
  type: FieldType;
  options: string[];
  min: number | null;
  max: number | null;
  required: boolean;
  agent: boolean;
  card: boolean;
}

export interface Preset {
  key: string;
  name: string;
  radius_m: number;
  fields: FieldDef[];
  builtin: boolean;
  updated_by_name: string | null;
}

export interface TeamMember {
  subject: string;
  name: string;
}

export interface SurveyLayer {
  id: string;
  key: string;
  name: string;
  one: string;
  colour: string;
  icon: string;
  radius_m: number;
  accuracy_m: number;
  area: number[];
  campaign: string;
  fields: FieldDef[];
  source_layer_key: string | null;
  target_layer_key: string | null;
  map_status: "published" | "paused" | "draft" | null;
  team: TeamMember[];
  team_can_delete: boolean;
  can_delete: boolean;
  status: "open" | "closed";
  published_version: number;
  published_at: string | null;
  published_by_name: string | null;
  counts: {
    proposed: number;
    approved: number;
    rejected: number;
    conflicts: number;
    captures: number;
  };
  can_manage: boolean;
}

export interface Group {
  id: string;
  name: string;
  agent_ids: string[];
}

export interface Overview {
  layers: SurveyLayer[];
  groups: Group[];
  presets: Preset[];
  can_manage: boolean;
}

export type AssigneeKind = "agent" | "unit" | "gouvernorat" | "group";
export interface Assignee {
  id?: string;
  kind: AssigneeKind;
  agent_id?: string | null;
  unit_id?: string | null;
  gouvernorat_code?: number | null;
  group_id?: string | null;
  label?: string;
}

export interface AgentHit {
  id: string;
  full_name: string;
  matricule: string;
  unit_id: string | null;
  gouvernorat_code: number;
}

export type Proposal =
  | "approved"
  | "rejected"
  | "conflict"
  | "confirmed"
  | "proposed";
export type Origin = "field" | "existing" | "admin" | "team";

export interface SurveyPoint {
  id: string;
  layer_id: string;
  number: number;
  code: string;
  lat: number;
  lon: number;
  accuracy_m: number | null;
  gouvernorat_code: number | null;
  delegation_id: number | null;
  values: Record<string, unknown>;
  origin: Origin;
  feature_ref: string | null;
  state: "proposed" | "approved" | "rejected";
  locked: boolean;
  moved_from: string | null;
  agents: number;
  captures: number;
  proposal: Proposal;
  decided_by_name: string | null;
  decided_at: string | null;
}

export interface Capture {
  id: string;
  client_id: string;
  layer_id: string;
  agent_name: string | null;
  lat: number;
  lon: number;
  accuracy_m: number;
  captured_at: string;
  received_at: string;
  values: Record<string, unknown>;
  status: "ok" | "weak" | "withdrawn";
  weak_decision: "accepted" | "rejected" | null;
  point_id: string | null;
  point_number: number | null;
}

export type ConflictKind =
  | "cross"
  | "border"
  | "weak"
  | "diff"
  | "withdrawn"
  | "update";
export type Action =
  | "adjacent" | "move" | "drop" | "separate" | "merge" | "accept" | "reject" | "keep" | "remove" | "update"; // prettier-ignore

export interface Conflict {
  id: string;
  key: string;
  kind: ConflictKind;
  layer_id: string;
  point: SurveyPoint | null;
  other: SurveyPoint | null;
  capture: Capture | null;
  distance_m: number | null;
  detail: Record<string, unknown>;
  status: "open" | "resolved";
  resolution: string | null;
  resolved_by_name: string | null;
  resolved_at: string | null;
}

/** The buttons of each row of the conflicts table; the destructive ones ask for a confirmation. */
export const ACTIONS: Readonly<Record<ConflictKind, readonly Action[]>> = {
  cross: ["adjacent", "move", "drop"],
  border: ["separate", "merge"],
  weak: ["accept", "reject"],
  diff: ["keep"],
  withdrawn: ["keep", "remove"],
  update: ["update", "keep"],
};
export const DESTRUCTIVE: ReadonlySet<Action> = new Set<Action>([
  "drop",
  "remove",
  "reject",
]);
export const KIND_TONE = {
  cross: "purple", border: "amber", weak: "red", diff: "orange", withdrawn: "slate", update: "teal",
} as const; // prettier-ignore
export const PROPOSAL_TONE = {
  approved: "green", rejected: "slate", conflict: "red", confirmed: "teal", proposed: "navy",
} as const; // prettier-ignore

export interface MapData {
  layer: SurveyLayer;
  points: SurveyPoint[];
  captures: Capture[];
  others: SurveyPoint[];
}

export interface ConflictsData {
  conflicts: Conflict[];
  duplicates: SurveyPoint[];
  counts: Partial<Record<ConflictKind, number>>;
}

export interface Check {
  key:
    | "conflicts"
    | "decided"
    | "spacing"
    | "area"
    | "accuracy"
    | "confirmation"
    | "fields"
    | "campaign"
    | "published_layers";
  ok: boolean;
  blocking: boolean;
  detail: Record<string, unknown>;
}

export interface BulkResult {
  added: number;
  merged_into_existing: number;
  changes: number;
  unchanged: number;
  new_points: number;
  outside_area: number;
  conflicts: number;
}

export interface ExistingLayer {
  key: string;
  name: Record<string, string>;
  colour: string;
  status: string;
  features: number;
  points: boolean;
  surveyed_by: string | null;
}

export interface NewLayer {
  key: string;
  name: string;
  one: string;
  template?: string | null;
  radius_m?: number | null;
  accuracy_m: number;
  colour: string;
  icon: string;
  area: number[];
  campaign: string;
}

export interface PointIn {
  lat: number;
  lon: number;
  values: Record<string, unknown>;
  accuracy_m?: number;
}

export const surveyKeys = {
  all: ["survey"] as const,
  overview: ["survey", "overview"] as const,
  map: (id: string) => ["survey", "map", id] as const,
  conflicts: (id: string) => ["survey", "conflicts", id] as const,
  check: (id: string) => ["survey", "check", id] as const,
  assignees: (id: string) => ["survey", "assignees", id] as const,
  existing: ["survey", "existing"] as const,
};

const B = "/api/v1/staff/survey";

export function surveyApi(api: ApiClient) {
  return {
    overview: (signal?: AbortSignal) => api.request<Overview>(B, { signal }),
    createLayer: (body: NewLayer) =>
      api.request<SurveyLayer>(`${B}/layers`, { method: "POST", body }),
    updateLayer: (
      id: string,
      body: Partial<SurveyLayer> & { fields?: FieldDef[] },
    ) =>
      api.request<SurveyLayer>(`${B}/layers/${id}`, { method: "PATCH", body }),
    deleteLayer: (id: string, confirm: string, withMap: boolean) =>
      api.request<undefined>(`${B}/layers/${id}`, {
        method: "DELETE",
        query: { confirm, with_map: withMap },
      }),
    putPreset: (
      key: string,
      body: { name: string; radius_m: number; fields?: FieldDef[] },
    ) => api.request<Preset[]>(`${B}/presets/${key}`, { method: "PUT", body }),
    deletePreset: (key: string) =>
      api.request<Preset[]>(`${B}/presets/${key}`, { method: "DELETE" }),
    existing: (signal?: AbortSignal) =>
      api.request<ExistingLayer[]>(`${B}/existing`, { signal }),
    callUp: (body: {
      layer_key: string;
      key: string;
      one: string;
      radius_m: number;
      accuracy_m: number;
    }) =>
      api.request<SurveyLayer>(`${B}/layers/from-existing`, {
        method: "POST",
        body,
      }),
    setTeam: (id: string, members: TeamMember[], canDelete: boolean) =>
      api.request<SurveyLayer>(`${B}/layers/${id}/team`, {
        method: "PUT",
        body: { members, can_delete: canDelete },
      }),
    assignees: (id: string, signal?: AbortSignal) =>
      api.request<Assignee[]>(`${B}/layers/${id}/assignees`, { signal }),
    setAssignees: (id: string, assignees: Assignee[]) =>
      api.request<Assignee[]>(`${B}/layers/${id}/assignees`, {
        method: "PUT",
        body: {
          assignees: assignees.map(({ id: _id, label: _label, ...a }) => a),
        },
      }),
    findAgents: (q: string, signal?: AbortSignal) =>
      api.request<AgentHit[]>(`${B}/agents`, { query: { q }, signal }),
    createGroup: (name: string, agentIds: string[]) =>
      api.request<Group>(`${B}/groups`, {
        method: "POST",
        body: { name, agent_ids: agentIds },
      }),
    map: (id: string, signal?: AbortSignal) =>
      api.request<MapData>(`${B}/layers/${id}/map`, { signal }),
    conflicts: (id: string, signal?: AbortSignal) =>
      api.request<ConflictsData>(`${B}/conflicts`, {
        query: { layer_id: id },
        signal,
      }),
    resolve: (conflictId: string, action: Action, toLayerId?: string) =>
      api.request<Conflict>(`${B}/conflicts/${conflictId}/resolve`, {
        method: "POST",
        body: { action, to_layer_id: toLayerId ?? null },
      }),
    split: (pointId: string, groups: string[][]) =>
      api.request<SurveyPoint[]>(`${B}/points/${pointId}/split`, {
        method: "POST",
        body: { groups },
      }),
    merge: (pointIds: string[], at: string | null) =>
      api.request<SurveyPoint>(`${B}/points/merge`, {
        method: "POST",
        body: { point_ids: pointIds, at },
      }),
    decide: (
      id: string,
      pointIds: string[],
      state: "approved" | "rejected" | "proposed",
    ) =>
      api.request<SurveyPoint[]>(`${B}/layers/${id}/decide`, {
        method: "POST",
        body: { point_ids: pointIds, state },
      }),
    approveConfirmed: (id: string) =>
      api.request<SurveyLayer>(`${B}/layers/${id}/approve-confirmed`, {
        method: "POST",
      }),
    updatePoint: (pointId: string, values: Record<string, unknown>) =>
      api.request<SurveyPoint>(`${B}/points/${pointId}`, {
        method: "PATCH",
        body: { values },
      }),
    addPoint: (id: string, body: PointIn) =>
      api.request<SurveyPoint>(`${B}/layers/${id}/points`, {
        method: "POST",
        body,
      }),
    bulk: (id: string, source: string, points: PointIn[]) =>
      api.request<BulkResult>(`${B}/layers/${id}/points/bulk`, {
        method: "POST",
        body: { source, points },
      }),
    check: (id: string, signal?: AbortSignal) =>
      api.request<{ ready: boolean; checks: Check[] }>(
        `${B}/layers/${id}/check`,
        { signal },
      ),
    publish: (id: string, show: boolean, audiences: Audience[]) =>
      api.request<{ map_layer_key: string; version: number; features: number }>(
        `${B}/layers/${id}/publish`,
        {
          method: "POST",
          body: { show, audiences },
        },
      ),
    visibility: (id: string, show: boolean) =>
      api.request<SurveyLayer>(`${B}/layers/${id}/visibility`, {
        method: "POST",
        query: { show },
      }),
    exportFile: (id: string, fmt: "geojson" | ExportFormat) =>
      api.requestRaw(`${B}/layers/${id}/export`, { query: { fmt } }),
  };
}

/** Coordinates as shown everywhere in the survey: WGS84, five decimals (about one metre). */
export function coords(lat: number, lon: number): string {
  return `${lat.toFixed(5)}, ${lon.toFixed(5)}`;
}

/** A circle of `radius` metres around a point, as a GeoJSON ring (the merge distance drawn on the map). */
export function circle(
  lat: number,
  lon: number,
  radius: number,
  steps = 32,
): [number, number][] {
  const out: [number, number][] = [];
  const dLat = radius / 111_320;
  const dLon = radius / (111_320 * Math.cos((lat * Math.PI) / 180));
  for (let i = 0; i <= steps; i++) {
    const a = (i / steps) * 2 * Math.PI;
    out.push([lon + dLon * Math.cos(a), lat + dLat * Math.sin(a)]);
  }
  return out;
}

const LAT_NAMES = ["lat", "latitude", "y", "خط العرض"];
const LON_NAMES = ["lon", "lng", "long", "longitude", "x", "خط الطول"];

/** Rows of a CSV (comma or semicolon) or GeoJSON file of points: their place and every other column as a value. */
export function parsePoints(text: string, name: string): PointIn[] {
  const trimmed = text.replace(/^\uFEFF/, "").trim();
  if (
    name.toLowerCase().endsWith(".geojson") ||
    name.toLowerCase().endsWith(".json") ||
    trimmed.startsWith("{")
  ) {
    const doc = JSON.parse(trimmed) as {
      features?: {
        geometry?: { type?: string; coordinates?: number[] };
        properties?: Record<string, unknown>;
      }[];
    };
    return (doc.features ?? [])
      .filter(
        (f) =>
          f.geometry?.type === "Point" && Array.isArray(f.geometry.coordinates),
      )
      .map((f) => {
        const [lon, lat] = f.geometry?.coordinates ?? [0, 0];
        return {
          lat: Number(lat),
          lon: Number(lon),
          values: { ...(f.properties ?? {}) },
        };
      });
  }
  const lines = trimmed.split(/\r?\n/).filter((l) => l.trim());
  if (lines.length < 2) return [];
  const sep =
    (lines[0] ?? "").includes(";") && !(lines[0] ?? "").includes(",")
      ? ";"
      : ",";
  const head = splitCsv(lines[0] ?? "", sep).map((h) => h.trim());
  const latI = head.findIndex((h) => LAT_NAMES.includes(h.toLowerCase()));
  const lonI = head.findIndex((h) => LON_NAMES.includes(h.toLowerCase()));
  if (latI < 0 || lonI < 0) throw new Error("no_lat_lon");
  return lines.slice(1).map((line) => {
    const cells = splitCsv(line, sep);
    const values: Record<string, unknown> = {};
    head.forEach((h, i) => {
      if (i !== latI && i !== lonI && cells[i] !== undefined && cells[i] !== "")
        values[h] = cells[i];
    });
    return { lat: Number(cells[latI]), lon: Number(cells[lonI]), values };
  });
}

function splitCsv(line: string, sep: string): string[] {
  const out: string[] = [];
  let cur = "";
  let quoted = false;
  for (let i = 0; i < line.length; i++) {
    const ch = line.charAt(i);
    if (ch === '"') {
      if (quoted && line[i + 1] === '"') {
        cur += '"';
        i++;
      } else quoted = !quoted;
    } else if (ch === sep && !quoted) {
      out.push(cur);
      cur = "";
    } else cur += ch;
  }
  out.push(cur);
  return out.map((c) => c.trim());
}

/** A slug for a new layer key from its name (the API checks the pattern again). */
export function keyFrom(name: string): string {
  const latin = name
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "");
  return /^[a-z][a-z0-9_]{1,39}$/.test(latin)
    ? latin
    : `survey_${Date.now().toString(36)}`;
}

/** A card value as text (numbers, yes/no and words; anything else is blank). */
export function text(v: unknown, fallback = ""): string {
  return typeof v === "string" ||
    typeof v === "number" ||
    typeof v === "boolean"
    ? String(v)
    : fallback;
}
