import type { FeatureCollection, MultiPolygon, Polygon } from "geojson";
import type { BuildingFile, BuildingGrid, BuildingsMapAxis, BuildingsState } from "./buildings";
import type { ApiClient } from "./api";
import { fetchExport, type ExportFormat } from "./exports";
import type { Download } from "./layersApi";

/** Disaster and crisis axes (phase L3, docs/phase-l/design-l3.md). */

export const AXIS_KINDS = ["flood", "forest_fire", "storm", "earthquake", "technological", "health", "other"] as const;
export type AxisKind = (typeof AXIS_KINDS)[number];
export const AXIS_LEVELS = [1, 2, 3, 4] as const;
export const DIRECTIVE_CATEGORIES = [
  "evacuation",
  "resources",
  "closure",
  "shelter",
  "support",
  "plan",
  "public_information",
  "other",
] as const;
export type DirectiveCategory = (typeof DIRECTIVE_CATEGORIES)[number];
export const EXECUTORS = ["regional", "central", "partner"] as const;
export type Executor = (typeof EXECUTORS)[number];
export type DirectiveStatus = "issued" | "received" | "in_progress" | "done" | "failed";
export const NEXT_STATUS: Readonly<Record<DirectiveStatus, readonly DirectiveStatus[]>> = {
  issued: ["received", "in_progress", "done", "failed"],
  received: ["in_progress", "done", "failed"],
  in_progress: ["done", "failed"],
  done: [],
  failed: [],
};
export type Area = Polygon | MultiPolygon;

/** Level colours (design system tones): 1 watch sky, 2 alert amber, 3 wide intervention orange, 4 disaster red. */
export const LEVEL_TONE: Readonly<Record<number, string>> = { 1: "sky", 2: "amber", 3: "orange", 4: "red" };

export interface Figures {
  incidents: number;
  incidents_open: number;
  deceased: number;
  injured: number;
  injured_serious: number;
  /** Report 16 (ز4): the casualties the crews recorded as taken to hospital. */
  transported?: number;
  rescued: number;
  trapped: number;
  evacuated: number;
  shelters: number;
  shelter_capacity: number;
  sheltered: number;
  resources: number;
  resources_by_kind: Record<string, number>;
  /** Report 15 (ح6): the means the partner bodies' seats engage (personnel, vehicles, aircraft, boats, machines). */
  partner_means?: Record<string, number>;
  volunteers: number;
  needs_open: number;
  decisions: number;
  decisions_done: number;
  decisions_failed: number;
  done_share: number | null;
  mean_hours_to_done: number | null;
}

export interface Axis {
  id: string;
  number: string;
  name: string;
  kind: AxisKind;
  scope: "gouvernorat" | "national";
  parent_id: string | null;
  gouvernorat_code: number | null;
  gouvernorat_name: string | null;
  gouvernorats: number[];
  area: Area | null;
  level: number;
  plan: string;
  status: "open" | "closed";
  opened_by_name: string | null;
  opened_at: string;
  closed_by_name: string | null;
  closed_at: string | null;
  closing: (Figures & { hours: number; summary?: string; part?: boolean }) | null;
  next_sitrep_at: string | null;
  memory_id: string | null;
  version: number;
  figures: Figures;
  children: Axis[];
  can_manage: boolean;
  can_command: boolean;
  /** 0157: the commander opens the closed axis to the partner bodies. */
  can_share?: boolean;
  /** 0157: «partial» (the commander may reopen it) or «final». */
  closure?: "partial" | "final" | null;
  can_reopen?: boolean;
  can_issue: boolean;
  /** The plan in force on the axis, a document of the register (phase L3b). */
  plan_document?: DocRef | null;
  /** The plans in force of the axis' hazard, national then of its gouvernorats (phase PL1). */
  hazard_plans?: DocRef[];
}

/** A document of the register (phase L3b) as an axis shows it. */
export interface DocRef {
  id: string;
  number: string;
  reference: string;
  title: string;
  kind: string;
  status: "draft" | "in_force" | "expired" | "repealed";
}

export interface AxisIncident {
  id: string;
  axis_id: string | null;
  category: string;
  severity: number | null;
  status: string;
  gouvernorat_code: number | null;
  lat: number | null;
  lon: number | null;
  opened_at: string;
  title: string | null;
  deceased: number;
  injured: number;
  rescued: number;
  resources: number;
  attached_by_name: string | null;
  attached_at: string | null;
  /** Self-audit item 4: backup requests of the teams not yet seen by the room, and what they ask for. */
  backup_open?: number;
  backup_items?: string[];
}

export interface Shelter {
  id: string;
  axis_id: string;
  name: string;
  lat: number | null;
  lon: number | null;
  capacity: number;
  occupants: number;
  updated_at: string;
  /** OS5: a shelter, or an isolation centre of a health crisis (still kept by the Civil Protection). */
  kind?: "shelter" | "isolation";
}

export interface Evacuation {
  id: string;
  axis_id: string;
  name: string;
  area: Area | null;
  evacuated: number;
  updated_at: string;
}

export interface Need {
  id: string;
  axis_id: string;
  label: string;
  quantity: number;
  status: "raised" | "met";
  created_by_name: string | null;
  created_at: string;
  met_at: string | null;
}

export interface Directive {
  id: string;
  axis_id: string;
  axis_number: string;
  number: number;
  kind: "recommendation" | "decision";
  category: DirectiveCategory;
  body: string;
  area: Area | null;
  executor: Executor;
  executor_name: string | null;
  due_at: string | null;
  status: DirectiveStatus;
  status_reason: string | null;
  issuer_role: "governor" | "minister" | "committee";
  issued_by_name: string | null;
  issued_at: string;
  signature: string | null;
  key_id: string | null;
  overridden_by: string | null;
  overdue: boolean;
  done_at: string | null;
  events: { status: string; reason: string | null; by_name: string | null; at: string; body_name?: string | null }[];
  can_update: boolean;
  /** 0148: the partner bodies it reaches: none (the rooms only), all, or the listed ones. */
  bodies_audience?: BodiesAudience;
  targets?: DirectiveTarget[];
  can_record_bodies?: boolean;
}

export type BodiesAudience = "none" | "all" | "listed";
export const BODIES_AUDIENCES: readonly BodiesAudience[] = ["none", "all", "listed"];

/** A body a directive reaches, with its own receipt (recorded by the room after the call, or by the body). */
export interface DirectiveTarget {
  body_id: string;
  body_name: string;
  body_mode: "contacted" | "inside";
  sub_unit: string | null;
  listed: boolean;
  status: DirectiveStatus;
  status_reason: string | null;
  channel: "phone" | "system" | null;
  updated_by_name: string | null;
  updated_at: string;
}

export interface Sitrep {
  id: string;
  axis_id: string;
  number: number;
  figures: Partial<Figures> & { level?: number };
  assessment: string;
  status: "draft" | "sent";
  created_at: string;
  sent_by_name: string | null;
  sent_at: string | null;
}

export interface AxisEvent {
  at: string;
  actor_name: string | null;
  kind: string;
  payload: Record<string, unknown>;
}

export interface AxisDetail {
  axis: Axis;
  incidents: AxisIncident[];
  shelters: Shelter[];
  evacuations: Evacuation[];
  needs: Need[];
  directives: Directive[];
  sitreps: Sitrep[];
  timeline: AxisEvent[];
  documents?: DocRef[];
}

export interface DeclarationRequest {
  id: string;
  gouvernorat_code: number;
  gouvernorat_name: string | null;
  name: string;
  kind: AxisKind;
  level: number;
  facts: string;
  incident_ids: string[];
  area: Area | null;
  status: "pending" | "accepted" | "rejected";
  created_by_name: string | null;
  created_at: string;
  decided_by_name: string | null;
  decided_at: string | null;
  decision_reason: string | null;
  axis_id: string | null;
}

export interface GouvernoratState {
  code: number;
  name: string;
  level: number | null;
  axes: number;
  incidents_open: number;
  resources: number;
  weight: number | null;
  deceased: number;
  evacuated: number;
  needs_open: number;
}

export interface CommandOverview {
  role: "governor" | "minister";
  gouvernorat_code: number | null;
  totals: Figures;
  axes: Axis[];
  gouvernorats: GouvernoratState[];
  needs: Need[];
  directives: Directive[];
  sitreps: Sitrep[];
  closed: Axis[];
}

/** The places of the chosen disasters and their summed figures (phase N, docs/phase-n/design-n.md §3). */
export interface DisasterMap {
  figures: Figures;
  areas: { id: string; level: number; area: Area | null }[];
  incidents: AxisIncident[];
  shelters: Shelter[];
  evacuations: Evacuation[];
}

export interface AxisBody {
  name: string;
  kind: AxisKind;
  level: number;
  gouvernorat_code?: number | null;
  area?: Area | null;
  plan?: string;
  incident_ids?: string[];
  national?: boolean;
  gouvernorats?: number[];
}

export interface RequestBody {
  name: string;
  kind: AxisKind;
  level: number;
  facts: string;
  incident_ids?: string[];
  area?: Area | null;
}

export interface DirectiveBody {
  kind: "recommendation" | "decision";
  category: DirectiveCategory;
  body: string;
  executor: Executor;
  executor_name?: string | null;
  due_at?: string | null;
  area?: Area | null;
  bodies_audience?: BodiesAudience;
  targets?: { body_id: string; sub_unit?: string | null }[];
}

// ---------------------------------------------------------------- OS14: people and places exposed on the axis area

export type ExposureGroupKey = "health" | "elderly" | "education" | "hazardous" | "transport" | "gathering";
export const EXPOSURE_GROUPS: readonly ExposureGroupKey[] = ["health", "elderly", "education", "hazardous", "transport", "gathering"];
/** Only the sensitive groups are drawn as points on the maps; the others are counted in the axis tab. */
export const DRAWN_GROUPS: readonly ExposureGroupKey[] = ["health", "elderly", "education"];
/** Core (direct danger) and ring (warning band): the design-system emergency red and amber. */
export const EXPOSURE_CORE = "#D7141A";
export const EXPOSURE_RING = "#C78F00";

export interface ExposurePlace {
  name: string;
  layer: string;
  lat: number;
  lon: number;
  zone: "core" | "ring";
}

export interface ExposureGroup {
  count: number;
  core: number;
  sensitive: boolean;
  items: ExposurePlace[];
}

export interface ExposureBrief {
  population: number;
  core_population: number;
  health: number;
  elderly: number;
  education: number;
  lines_cut: number;
  ring_m: number;
  at: string;
}

export interface Exposure {
  axis_id: string;
  axis_number: string;
  axis_name: string;
  kind: string;
  ring_m: number;
  core_km2: number;
  area_km2: number;
  population: { estimate: number; low: number; high: number; core: number; core_low: number; core_high: number };
  delegations: {
    id: number;
    name_ar: string;
    name_fr: string;
    gouvernorat_code: number;
    population: number;
    area_share: number;
    low: number;
    high: number;
    estimate: number;
    core: number;
  }[];
  groups: Record<ExposureGroupKey, ExposureGroup>;
  lines: { layer: string; name: string; km: number; cut: boolean }[];
  brief: ExposureBrief;
  sources: { census: string; layers: { layer: string; to_verify: boolean }[] };
  ring: Area | null;
  computed_at: string;
  computed_by: string | null;
  stale: boolean;
}

export interface ExposureState {
  estimate: Exposure | null;
  default_ring_m: number;
  rings: number[];
  can_compute: boolean;
  has_area: boolean;
}

// After the crisis (0149): the lessons learned and recommendations of an axis, followed after it closes.
export const LESSON_KINDS = ["lesson", "recommendation"] as const;
export type AxisLessonKind = (typeof LESSON_KINDS)[number];
export type AxisLessonStatus = "open" | "in_progress" | "done" | "dropped";

export interface AxisLesson {
  id: string;
  axis_id: string;
  kind: AxisLessonKind;
  text: string;
  owner: string | null;
  due_on: string | null;
  status: AxisLessonStatus;
  proof: string | null;
  drop_reason: string | null;
  overdue: boolean;
  deposited_at: string | null;
  created_by_name: string | null;
  created_at: string;
  updated_by_name: string | null;
  updated_at: string;
}

export interface AxisLessonPatch {
  text?: string;
  owner?: string | null;
  due_on?: string | null;
  status?: "open" | "in_progress" | "done";
  proof?: string | null;
}

// Partner bodies' seats in the crisis committee (0156): each seat scoped to its body, sub-unit and field; the bodies'
// structured updates; the automatic attachment (off by default) and the routing of attached interventions.
export const SEAT_ZONES = ["crisis_area", "coast", "delegations", "on_order"] as const;
export type SeatZone = (typeof SEAT_ZONES)[number];
export type SeatRoute = "info" | "request";
export const SEAT_MEANS = ["personnel", "vehicles", "aircraft", "boats", "machines"] as const;
export type SeatMeans = Record<(typeof SEAT_MEANS)[number], number>;

export interface Seat {
  id: string;
  axis_id: string;
  body_id: string;
  body_name: string;
  sub_unit: string | null;
  zone: SeatZone;
  zone_label: string | null;
  delegation_ids: number[];
  delegation_names: string[];
  categories: string[];
  account_id: string | null;
  holder: string | null;
  holder_phone: string | null;
  status: "active" | "frozen";
  freeze_reason: string | null;
  opened_by_name: string | null;
  opened_at: string;
  updated_by_name: string | null;
  updated_at: string;
  updates: number;
  last_update_at: string | null;
  routed: number;
  unreceived: number;
}

export interface SeatPreset {
  body_hint: string;
  sub_unit: string;
  zone: SeatZone;
  zone_label: string;
  categories: string[];
}

export interface SeatsState {
  crisis_active: boolean;
  auto_attach: boolean;
  auto_route: SeatRoute;
  can_manage: boolean;
  can_record: boolean;
  items: Seat[];
  presets: SeatPreset[];
}

export interface SeatIn {
  body_id: string;
  sub_unit?: string | null;
  zone: SeatZone;
  zone_label?: string | null;
  delegation_ids?: number[];
  categories: string[];
  holder_name?: string | null;
  holder_phone?: string | null;
}

export type SeatPatch = Partial<Omit<SeatIn, "body_id">>;

export interface SeatUpdate {
  id: string;
  seat_id: string;
  axis_id: string;
  body_id: string;
  body_name: string;
  sub_unit: string | null;
  done: string | null;
  means: SeatMeans;
  needs: string | null;
  difficulties: string | null;
  tally: string | null;
  visibility: "shared" | "committee";
  channel: "system" | "phone" | "radio";
  posted_by_name: string | null;
  posted_at: string;
  status: "active" | "archived";
  archive_reason: string | null;
}

export interface SeatUpdateIn {
  done?: string | null;
  means?: Partial<SeatMeans>;
  needs?: string | null;
  difficulties?: string | null;
  tally?: string | null;
  visibility: "shared" | "committee";
  channel: "phone" | "radio";
}

export interface SeatRouting {
  seat_id: string;
  body_name: string;
  sub_unit: string | null;
  incident_id: string;
  category: string;
  gouvernorat_code: number | null;
  delegation: string | null;
  lat: number | null;
  lon: number | null;
  opened_at: string;
  incident_status: string;
  injured: number;
  deceased: number;
  rescued: number;
  mode: SeatRoute;
  routed_at: string;
  received_at: string | null;
  received_by_name: string | null;
}

// Yamen 2026-12-04 (0157): a closed axis opened, read-only, to the partner body that asked (or to all of them).
export interface AxisShare {
  id: string;
  axis_id: string;
  body_id: string | null;
  body_name: string | null;
  request: string;
  status: "shared" | "withdrawn";
  shared_by_name: string | null;
  shared_at: string;
  withdrawn_by_name: string | null;
  withdrawn_at: string | null;
  withdraw_reason: string | null;
}

export const crisisKeys = {
  all: ["crisis"] as const,
  axes: (status: "open" | "closed") => ["crisis", "axes", status] as const,
  axis: (id: string) => ["crisis", "axis", id] as const,
  suggestions: (id: string) => ["crisis", "suggestions", id] as const,
  requests: (status: "pending" | "decided") => ["crisis", "requests", status] as const,
  command: ["crisis", "command"] as const,
  boundaries: ["crisis", "boundaries"] as const,
  disasterMap: (ids: readonly string[]) => ["crisis", "disasterMap", ...ids] as const,
  exposure: (id: string) => ["crisis", "exposure", id] as const,
  exposureMap: ["crisis", "exposureMap"] as const,
  lessons: (id: string, q: string, dropped: boolean) => ["crisis", "lessons", id, q, dropped] as const,
  shares: (id: string, q: string, withdrawn: boolean) => ["crisis", "shares", id, q, withdrawn] as const,
  seats: (id: string, q: string, frozen: boolean) => ["crisis", "seats", id, q, frozen] as const,
  seatUpdates: (id: string, q: string, archived: boolean) => ["crisis", "seat-updates", id, q, archived] as const,
  seatRoutings: (id: string) => ["crisis", "seat-routings", id] as const,
  bodyDirectives: (bodyId: string, axisId: string | null) => ["crisis", "body-directives", bodyId, axisId ?? ""] as const,
  buildings: (id: string) => ["crisis", "buildings", id] as const,
  building: (id: string, n: number) => ["crisis", "buildings", id, n] as const,
  buildingGrid: (kind: string) => ["crisis", "buildingGrid", kind] as const,
  buildingsMap: ["crisis", "buildingsMap"] as const,
};

const C = "/api/v1/staff/crisis";
const enc = encodeURIComponent;

export function crisisApi(api: ApiClient) {
  const axis = (id: string) => `${C}/axes/${enc(id)}`;
  return {
    crisisAxes: (status: "open" | "closed", signal?: AbortSignal) =>
      api.request<{ items: Axis[] }>(`${C}/axes`, { query: { status }, signal }).then((b) => b.items),
    crisisAxis: (id: string, signal?: AbortSignal) => api.request<AxisDetail>(axis(id), { signal }),
    disasterMap: (ids: readonly string[], signal?: AbortSignal) =>
      api.request<DisasterMap>(`${C}/disasters/map`, { query: { axis: ids }, signal }),
    openAxis: (body: AxisBody) => api.request<Axis>(`${C}/axes`, { method: "POST", body }),
    updateAxis: (
      id: string,
      body: {
        version: number;
        level?: number;
        plan?: string;
        area?: Area;
        reason?: string;
        plan_document_id?: string;
        clear_plan_document?: boolean;
      },
    ) =>
      api.request<Axis>(axis(id), { method: "PATCH", body }),
    escalateAxis: (id: string, gouvernorats: number[], reason: string) =>
      api.request<Axis>(`${axis(id)}/escalate`, { method: "POST", body: { gouvernorats, reason } }),
    // A final closing brings the gouvernorats back to the «normal» level unless the commander keeps them (reset_levels).
    closeAxis: (id: string, summary: string, final = true, resetLevels = true) =>
      api.request<Axis>(`${axis(id)}/close`, { method: "POST", body: { summary, final, reset_levels: resetLevels } }),
    // Yamen 2026-12-04: the crisis summary through the reports engine (PDF, Excel, CSV), open or closed.
    exportAxisSummary: (id: string, format: ExportFormat, lang: string): Promise<Download> =>
      fetchExport(api, `${axis(id)}/summary/export`, format, "crisis-summary", { query: { lang } }),
    // 0157: the commander's order to reopen a partially closed axis.
    reopenAxis: (id: string, reason: string) => api.request<Axis>(`${axis(id)}/reopen`, { method: "POST", body: { reason } }),
    axisSuggestions: (id: string, signal?: AbortSignal) =>
      api.request<{ items: AxisIncident[] }>(`${axis(id)}/suggestions`, { signal }).then((b) => b.items),
    attachAxisIncident: (id: string, incidentId: string) =>
      api.request<undefined>(`${axis(id)}/incidents`, { method: "POST", body: { incident_id: incidentId } }),
    detachAxisIncident: (id: string, incidentId: string, reason: string) =>
      api.request<undefined>(`${axis(id)}/incidents/${enc(incidentId)}/detach`, { method: "POST", body: { reason } }),
    dismissAxisSuggestion: (id: string, incidentId: string) =>
      api.request<undefined>(`${axis(id)}/suggestions/${enc(incidentId)}/dismiss`, { method: "POST", body: {} }),
    addShelter: (id: string, body: { name: string; capacity: number; occupants: number; kind?: "shelter" | "isolation" }) =>
      api.request<Shelter>(`${axis(id)}/shelters`, { method: "POST", body }),
    updateShelter: (id: string, shelterId: string, body: { capacity?: number; occupants?: number }) =>
      api.request<Shelter>(`${axis(id)}/shelters/${enc(shelterId)}`, { method: "PATCH", body }),
    addEvacuation: (id: string, body: { name: string; evacuated: number; area?: Area | null }) =>
      api.request<Evacuation>(`${axis(id)}/evacuations`, { method: "POST", body }),
    updateEvacuation: (id: string, evacuationId: string, evacuated: number) =>
      api.request<Evacuation>(`${axis(id)}/evacuations/${enc(evacuationId)}`, { method: "PATCH", body: { evacuated } }),
    raiseNeed: (id: string, body: { label: string; quantity: number }) =>
      api.request<Need>(`${axis(id)}/needs`, { method: "POST", body }),
    needMet: (id: string, needId: string) =>
      api.request<Need>(`${axis(id)}/needs/${enc(needId)}/met`, { method: "POST", body: {} }),
    issueAxisDirective: (id: string, body: DirectiveBody) =>
      api.request<Directive>(`${axis(id)}/directives`, { method: "POST", body }),
    directiveBodyStatus: (directiveId: string, bodyId: string, status: DirectiveStatus, reason: string) =>
      api.request<Directive>(`${C}/directives/${enc(directiveId)}/bodies/${enc(bodyId)}/status`, {
        method: "POST",
        body: { status, reason, channel: "phone" },
      }),
    bodyDirectives: (bodyId: string, axisId: string | null, signal?: AbortSignal) =>
      api.request<{ items: Directive[] }>(`${C}/bodies/${enc(bodyId)}/directives`, {
        query: { axis_id: axisId ?? undefined },
        signal,
      }),
    axisDirectiveStatus: (directiveId: string, status: DirectiveStatus, reason: string) =>
      api.request<Directive>(`${C}/directives/${enc(directiveId)}/status`, { method: "POST", body: { status, reason } }),
    draftSitrep: (id: string) => api.request<Sitrep>(`${axis(id)}/sitreps`, { method: "POST", body: {} }),
    sendSitrep: (sitrepId: string, assessment: string) =>
      api.request<Sitrep>(`${C}/sitreps/${enc(sitrepId)}/send`, { method: "POST", body: { assessment } }),
    declarationRequests: (status: "pending" | "decided", signal?: AbortSignal) =>
      api.request<{ items: DeclarationRequest[] }>(`${C}/requests`, { query: { status }, signal }).then((b) => b.items),
    requestDeclaration: (body: RequestBody) =>
      api.request<DeclarationRequest>(`${C}/requests`, { method: "POST", body }),
    decideRequest: (requestId: string, accept: boolean, reason: string) =>
      api.request<DeclarationRequest>(`${C}/requests/${enc(requestId)}/decide`, {
        method: "POST",
        body: { accept, reason },
      }),
    crisisCommand: (signal?: AbortSignal) => api.request<CommandOverview>(`${C}/command`, { signal }),
    crisisBoundaries: (signal?: AbortSignal) => api.request<FeatureCollection>(`${C}/boundaries`, { signal }),
    crisisExposure: (id: string, signal?: AbortSignal) => api.request<ExposureState>(`${axis(id)}/exposure`, { signal }),
    computeExposure: (id: string, ring_m: number | null) =>
      api.request<Exposure>(`${axis(id)}/exposure`, { method: "POST", body: { ring_m } }),
    crisisExposureMap: (signal?: AbortSignal) =>
      api.request<{ items: Exposure[] }>(`${C}/exposure/map`, { signal }).then((b) => b.items),
    // OS15: the building damage cards of the axis.
    axisBuildings: (id: string, signal?: AbortSignal) => api.request<BuildingsState>(`${axis(id)}/buildings`, { signal }),
    axisBuilding: (id: string, n: number, signal?: AbortSignal) =>
      api.request<BuildingFile>(`${axis(id)}/buildings/${n}`, { signal }),
    buildingGrid: (kind: string, signal?: AbortSignal) => api.request<BuildingGrid>(`${C}/buildings/grid/${enc(kind)}`, { signal }),
    buildingWarning: (id: string, n: number) =>
      api.request<{ building: number; warning_id: string }>(`${axis(id)}/buildings/${n}/warning`, { method: "POST", body: {} }),
    buildingSectors: (id: string, sectors: { name: string; estimated: number }[]) =>
      api.request<BuildingsState>(`${axis(id)}/buildings/sectors`, { method: "PUT", body: { sectors } }),
    buildingsMap: (signal?: AbortSignal) =>
      api.request<{ items: BuildingsMapAxis[] }>(`${C}/buildings/map`, { signal }).then((b) => b.items),
    // After the crisis (0149): lessons learned and recommendations.
    axisLessons: (id: string, q: string, dropped: boolean, signal?: AbortSignal) =>
      api.request<AxisLesson[]>(`${axis(id)}/lessons`, { query: { q: q || undefined, dropped }, signal }),
    exportAxisLessons: (id: string, q: string, dropped: boolean, format: ExportFormat): Promise<Download> =>
      fetchExport(api, `${axis(id)}/lessons/export`, format, "crisis-lessons", { query: { q: q || undefined, dropped } }),
    addAxisLesson: (id: string, body: { kind: AxisLessonKind; text: string; owner?: string | null; due_on?: string | null }) =>
      api.request<AxisLesson>(`${axis(id)}/lessons`, { method: "POST", body }),
    editAxisLesson: (lessonId: string, body: AxisLessonPatch) =>
      api.request<AxisLesson>(`${C}/lessons/${enc(lessonId)}`, { method: "PATCH", body }),
    dropAxisLesson: (lessonId: string, reason: string) =>
      api.request<AxisLesson>(`${C}/lessons/${enc(lessonId)}/drop`, { method: "POST", body: { reason } }),
    // Yamen 2026-12-04 (0157): the closed axis opened to the partner bodies, a national memory.
    axisShares: (id: string, q: string, withdrawn: boolean, signal?: AbortSignal) =>
      api.request<AxisShare[]>(`${axis(id)}/shares`, { query: { q: q || undefined, withdrawn }, signal }),
    exportAxisShares: (id: string, q: string, withdrawn: boolean, format: ExportFormat): Promise<Download> =>
      fetchExport(api, `${axis(id)}/shares/export`, format, "crisis-axis-shares", { query: { q: q || undefined, withdrawn } }),
    shareAxis: (id: string, body: { body_id: string | null; request: string }) =>
      api.request<AxisShare>(`${axis(id)}/shares`, { method: "POST", body }),
    withdrawAxisShare: (id: string, shareId: string, reason: string) =>
      api.request<AxisShare>(`${axis(id)}/shares/${enc(shareId)}/withdraw`, { method: "POST", body: { reason } }),
    depositAxisLessons: (id: string) =>
      api.request<{ memory_id: string; deposited: number }>(`${axis(id)}/lessons/deposit`, { method: "POST", body: {} }),
    // Partner bodies' seats (0156).
    axisSeats: (id: string, q: string, frozen: boolean, signal?: AbortSignal) =>
      api.request<SeatsState>(`${axis(id)}/seats`, { query: { q: q || undefined, frozen }, signal }),
    exportAxisSeats: (id: string, q: string, frozen: boolean, format: ExportFormat): Promise<Download> =>
      fetchExport(api, `${axis(id)}/seats/export`, format, "crisis-seats", { query: { q: q || undefined, frozen } }),
    openSeat: (id: string, body: SeatIn) => api.request<Seat>(`${axis(id)}/seats`, { method: "POST", body }),
    editSeat: (seatId: string, body: SeatPatch) =>
      api.request<Seat>(`${C}/seats/${enc(seatId)}`, { method: "PATCH", body }),
    freezeSeat: (seatId: string, reason: string) =>
      api.request<Seat>(`${C}/seats/${enc(seatId)}/freeze`, { method: "POST", body: { reason } }),
    setAutoAttach: (id: string, autoAttach: boolean, autoRoute: SeatRoute) =>
      api.request<SeatsState>(`${axis(id)}/auto-attach`, {
        method: "PUT",
        body: { auto_attach: autoAttach, auto_route: autoRoute },
      }),
    seatUpdates: (id: string, q: string, archived: boolean, signal?: AbortSignal) =>
      api.request<SeatUpdate[]>(`${axis(id)}/seat-updates`, { query: { q: q || undefined, archived }, signal }),
    exportSeatUpdates: (id: string, q: string, archived: boolean, format: ExportFormat): Promise<Download> =>
      fetchExport(api, `${axis(id)}/seat-updates/export`, format, "crisis-seat-updates", {
        query: { q: q || undefined, archived },
      }),
    recordSeatUpdate: (seatId: string, body: SeatUpdateIn) =>
      api.request<SeatUpdate>(`${C}/seats/${enc(seatId)}/updates`, { method: "POST", body }),
    archiveSeatUpdate: (updateId: string, reason: string) =>
      api.request<SeatUpdate>(`${C}/seat-updates/${enc(updateId)}/archive`, { method: "POST", body: { reason } }),
    seatRoutings: (id: string, signal?: AbortSignal) =>
      api.request<SeatRouting[]>(`${axis(id)}/seat-routings`, { signal }),
    exportSeatRoutings: (id: string, format: ExportFormat): Promise<Download> =>
      fetchExport(api, `${axis(id)}/seat-routings/export`, format, "crisis-seat-routings"),
  };
}

/** Every axis of a family (a national root and its sub-axes) in one list. */
export function flatten(axes: readonly Axis[]): Axis[] {
  return axes.flatMap((a) => [a, ...a.children]);
}

/** Bounding box [w, s, e, n] of polygons, or null. */
export function areaBounds(areas: readonly (Area | null | undefined)[]): [number, number, number, number] | null {
  let w = Infinity;
  let s = Infinity;
  let e = -Infinity;
  let n = -Infinity;
  const visit = (ring: number[][]) => {
    for (const [x = 0, y = 0] of ring) {
      w = Math.min(w, x);
      e = Math.max(e, x);
      s = Math.min(s, y);
      n = Math.max(n, y);
    }
  };
  for (const area of areas) {
    if (!area) continue;
    const polygons = area.type === "Polygon" ? [area.coordinates] : area.coordinates;
    for (const polygon of polygons) for (const ring of polygon) visit(ring);
  }
  return Number.isFinite(w) ? [w, s, e, n] : null;
}

/** Hours until a time (negative when past). */
export function hoursUntil(iso: string | null, now = Date.now()): number | null {
  return iso ? (new Date(iso).getTime() - now) / 3_600_000 : null;
}
