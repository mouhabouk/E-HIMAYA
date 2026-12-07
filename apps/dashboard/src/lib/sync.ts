/**
 * Data sync (Yamen 2026-11-17; additions/37-data-sync/plan.md): a point or a card updated anywhere reaches every map,
 * layer and screen. The live channel carries `data.changed` within seconds; while it is down, the dashboard polls
 * `/api/v1/staff/sync/changes` on the period the system administrator set (20 s by default). An item names what
 * changed (kind, row, layer, who, when, fields), never its content: the screens reload it through their own queries.
 */
import type { QueryClient, QueryKey } from "@tanstack/react-query";
import type { ApiClient } from "./api";

export const SYNC_SETTING = "sync.data";
const S = "/api/v1/staff/sync";

export type SyncSurface =
  | "dashboard"
  | "centre_screen"
  | "staff_app"
  | "survey_app"
  | "portal"
  | "citizen_app";
export const SYNC_SURFACES: readonly SyncSurface[] = [
  "dashboard",
  "centre_screen",
  "staff_app",
  "survey_app",
  "portal",
  "citizen_app",
];
export type SyncMode = "live" | "poll";

export interface SyncItem {
  source: "journal" | "log";
  seq: number;
  kind: string;
  id: string;
  op: "I" | "U" | "D";
  layer: string | null;
  gouvernorat_code: number | null;
  at: string;
  by: string | null;
  fields: string[];
}

export interface SyncRule {
  surface: string;
  mode: SyncMode;
  every_s: number;
  on: boolean;
  pulse: boolean;
  resurvey_days: number;
}

export interface SyncChanges {
  cursor: string;
  items: SyncItem[];
  rule: SyncRule;
  reset: boolean;
}

export interface SyncHistoryEntry {
  at: string;
  op: string;
  action: string;
  by: string | null;
  fields: string[];
}

export interface SurfaceRule {
  mode: SyncMode;
  every_s: number | null;
  on: boolean;
}

export interface SyncSettings {
  default_s: number;
  surfaces: Record<SyncSurface, SurfaceRule>;
  pulse: boolean;
  resurvey_days: number;
}

export interface SyncClientRow {
  surface: string;
  label: string;
  name: string | null;
  gouvernorat_code: number | null;
  last_seen: string;
  every_s: number;
  state: "ok" | "late" | "offline";
}

export interface SyncMonitor {
  settings: SyncSettings;
  clients: SyncClientRow[];
  latest: SyncItem[];
  today: number;
}

const DEFAULT_RULES: Record<SyncSurface, SurfaceRule> = {
  dashboard: { mode: "live", every_s: null, on: true },
  centre_screen: { mode: "live", every_s: null, on: true },
  staff_app: { mode: "poll", every_s: null, on: true },
  survey_app: { mode: "poll", every_s: null, on: true },
  portal: { mode: "poll", every_s: 60, on: true },
  citizen_app: { mode: "poll", every_s: 120, on: true },
};

export const DEFAULT_SYNC: SyncSettings = {
  default_s: 20,
  surfaces: DEFAULT_RULES,
  pulse: true,
  resurvey_days: 30,
};

const num = (v: unknown, min: number, max: number, fallback: number): number =>
  typeof v === "number" && Number.isInteger(v) && v >= min && v <= max
    ? v
    : fallback;

/** The stored value, every field checked; what is missing or out of range takes its default. */
export function syncSettingsOf(value: unknown): SyncSettings {
  const v =
    value && typeof value === "object"
      ? (value as Record<string, unknown>)
      : {};
  const stored =
    v.surfaces && typeof v.surfaces === "object"
      ? (v.surfaces as Record<string, unknown>)
      : {};
  const surfaces = { ...DEFAULT_RULES };
  for (const s of SYNC_SURFACES) {
    const r =
      stored[s] && typeof stored[s] === "object"
        ? (stored[s] as Record<string, unknown>)
        : {};
    surfaces[s] = {
      mode:
        r.mode === "live" || r.mode === "poll" ? r.mode : DEFAULT_RULES[s].mode,
      every_s:
        r.every_s === null
          ? null
          : num(r.every_s, 5, 300, DEFAULT_RULES[s].every_s ?? 0) || null,
      on: typeof r.on === "boolean" ? r.on : true,
    };
  }
  return {
    default_s: num(v.default_s, 5, 300, DEFAULT_SYNC.default_s),
    surfaces,
    pulse: typeof v.pulse === "boolean" ? v.pulse : DEFAULT_SYNC.pulse,
    resurvey_days: num(v.resurvey_days, 0, 365, DEFAULT_SYNC.resurvey_days),
  };
}

/** The period of a surface: its own, else the default. */
export function everyS(settings: SyncSettings, surface: SyncSurface): number {
  return settings.surfaces[surface].every_s ?? settings.default_s;
}

/** A setting the server would refuse, as a key of `sync.error.*`, or null. */
export function checkSyncSettings(s: SyncSettings): string | null {
  const bad = (n: number | null) =>
    n !== null && (!Number.isInteger(n) || n < 5 || n > 300);
  if (bad(s.default_s) || SYNC_SURFACES.some((k) => bad(s.surfaces[k].every_s)))
    return "period";
  if (
    !Number.isInteger(s.resurvey_days) ||
    s.resurvey_days < 0 ||
    s.resurvey_days > 365
  )
    return "days";
  return null;
}

export const syncKeys = {
  all: ["sync"] as const,
  monitor: ["sync", "monitor"] as const,
  links: (kind: LinkKind, state: LinkState) =>
    ["sync", "links", kind, state] as const,
  history: (kind: string, id: string) => ["sync", "history", kind, id] as const,
};

/**
 * The queries each kind of change makes stale (their roots: every filter and bbox of them). The audit of Yamen
 * 2026-11-18 («one piece of information across the whole platform») added every card more than one surface shows.
 */
const STALE: Readonly<Record<string, readonly QueryKey[]>> = {
  layer_feature: [["layers"], ["map-layer"]],
  layer: [["layers"], ["map-layer"]],
  basemap: [["basemap"]],
  call_transcript: [["call-transcript"]],
  survey_point: [["survey"]],
  survey_layer: [["survey"]],
  aw_marker: [["address-warnings"]],
  org: [
    ["orgs"],
    ["org"],
    ["orgs-map"],
    ["org-visits"],
    ["prevention-visits"],
    ["hospital-accounts"],
    ["certificates"],
    ["account-requests"],
  ],
  org_kinds: [["org-kinds"]],
  incident_site: [["incident-sites"]],
  unit: [["units"], ["resources-map"], ["inventory"]],
  reposition: [["resources"], ["resources-map"], ["field-map"]],
  report_template: [["crew"]],
  unit_log: [["unit-log"]],
  crisis_command: [["crisis-command"]],
  incoming_instruction: [["crisis-command"]],
  display: [["screens"]],
  shelter: [["crisis"]],
  building: [["crisis"]],
  crisis: [
    ["crisis"],
    ["active-alerts"],
    ["crisis-command", "register"],
    ["memory", "lessons"],
  ],
  checklist: [["checklist"], ["crisis"]],
  // Self-audit item 8: the one queue of account requests reads the partner bodies' members too.
  liaison_body: [["liaison"], ["account-requests"]],
  // OS25: the bodies informed and the team's report move the life of the report.
  liaison_incident: [["liaison"], ["life"]],
  liaison_inbound: [["liaison"]],
  programme_point: [["programmes"], ["layers"]],
  hospital: [
    ["hospital-capacity-map"],
    ["axis-capacity"],
    ["incident-hospitals"],
    ["hospital-accounts"],
    ["hospital-proposals"],
    ["hospital-specialties"],
    ["cap"],
    ["account-requests"],
  ],
  beach: [["coastal"], ["layers"]],
  // The idle timeout of the staff sessions travels with the caller's features (`idle_minutes`).
  setting: [["platform-settings"], ["sync"], ["features", "mine"]],
  features: [["features"]],
  resource_request: [["resource-requests"]],
  shift_exchange: [["shift-exchange"]],
  roster: [["schedule"], ["crew"]],
  inspection: [
    ["inspections"],
    ["inspection-results"],
    ["inspection-admin"],
    ["field-map"],
    ["memory", "lessons"],
  ],
  kit: [["consumables"]],
  stock: [["inventory"], ["consumables"]],
  agent: [["inventory"], ["personnel"], ["schedule"]],
  auditor_note: [["auditor"], ["auditor-inbox"]],
  reference: [["references"]],
  river_point: [["forecast-sources"]],
  fire_readiness: [["fire-readiness"]],
  weather_rule: [["weather-grid"], ["weather-at"], ["platform-settings"]],
  drone_zone: [["drones"]],
  camera_tower: [["towers"]],
  sensor: [["sensors"]],
  guide: [["emergency-guide"]],
  tips: [["safety-tips"]],
  par: [["par"], ["field-map"], ["life"], ["field-drawing"]],
  // OS26: the shared intervention field map (the drawings, their history, the symbols the administrator lists).
  field_drawing: [["field-drawing"]],
  field_symbol: [["field-drawing"]],
  snacr: [["snacr"]],
  drill: [["drills"], ["memory", "lessons"]],
  register: [["register"], ["memory", "lessons"]],
  memory: [["memory"]],
  strategy: [["strategies"]],
  window: [["window"]],
  cap_partner: [["cap"]],
  call_card: [["call-cards"]],
  rewards: [["reward-rules"], ["reward-settings"]],
  ai: [
    ["ai-settings"],
    ["ai-status"],
    ["learning"],
    ["model-cards"],
    ["anomalies"],
  ],
  sync_link: [["sync"]],
  // Self-audit items 6 and 10: the one register of lessons and the programme read the securings too.
  securing: [["securings"], ["memory", "lessons"], ["schedule"]],
  // OS11: the devices tab of the fleet and the vehicle card of the map.
  tracker: [["tracking"], ["field-map"]],
  // OS11 package B: the odometer, the oil (and its map layer), the vouchers, the fuel, the costs and their settings.
  upkeep: [["tracking"], ["consumables", "accounting"]],
  // Stops outside the stations: the tab, the «stops» layer of the map and the alert of the decision window.
  stops: [["tracking"], ["window"]],
  // OS16: the training page (library, held updates, campaigns, board, results) and the agent file reload together.
  training_library: [["training"]],
  training_topic: [["training"]],
  training_lesson: [["training"]],
  training_question: [["training"]],
  training_media: [["training"]],
  training_campaign: [["training"]],
  training_result: [["training"]],
  training_slot: [["training"]],
};

/** The kinds of change the dashboard and the centre screen reload (tests/test_sync_registry.py reads this list). */
export const SYNC_KINDS: readonly string[] = Object.keys(STALE);

/**
 * Mark stale what the items changed (once per root), and the history of every card they touched. A kind no screen
 * named yet (a table added after this build: the server names it «schema.table») reloads every query on screen, so a
 * new idea follows the sync the day it ships (Yamen 2026-11-18, «the sync principle applies automatically»).
 */
export function applySyncItems(
  qc: QueryClient,
  items: readonly SyncItem[],
): void {
  const roots = new Map<string, QueryKey>();
  let unknown = false;
  for (const item of items) {
    const keys = STALE[item.kind];
    if (keys === undefined) unknown = true;
    for (const key of keys ?? []) roots.set(JSON.stringify(key), key);
    roots.set(
      JSON.stringify(syncKeys.history(item.kind, item.id)),
      syncKeys.history(item.kind, item.id),
    );
  }
  if (unknown) {
    void qc.invalidateQueries({ refetchType: "active" });
    return;
  }
  for (const key of roots.values())
    void qc.invalidateQueries({ queryKey: key });
}

/** Step 3 (Yamen 2026-11-18): the places kept twice, linked to their map feature. */
export const LINK_KINDS = [
  "shelter",
  "liaison_body",
  "programme_point",
  "org",
] as const;
export type LinkKind = (typeof LINK_KINDS)[number];
export const LINK_STATES = ["suggested", "unlinked", "linked"] as const;
export type LinkState = (typeof LINK_STATES)[number];
/** The radius of a suggestion, as the server reads it (``links.RADIUS_M``). */
export const LINK_RADIUS_M = 150;

export interface LinkedFeature {
  id: string;
  name: string;
  layer: string;
  layer_name: Record<string, string>;
  distance_m: number;
}

export interface LinkRow {
  kind: LinkKind;
  id: string;
  name: string;
  lat: number | null;
  lon: number | null;
  feature: LinkedFeature | null;
  suggestion: LinkedFeature | null;
}

export function syncApi(api: ApiClient) {
  return {
    syncChanges: (since: string | null, label: string, signal?: AbortSignal) =>
      api.request<SyncChanges>(`${S}/changes`, {
        query: { surface: "dashboard", since: since ?? undefined, label },
        signal,
      }),
    syncHistory: (kind: string, id: string, signal?: AbortSignal) =>
      api.request<SyncHistoryEntry[]>(`${S}/history`, {
        query: { kind, id },
        signal,
      }),
    syncMonitor: (signal?: AbortSignal) =>
      api.request<SyncMonitor>(`${S}/monitor`, { signal }),
    syncLinks: (kind: LinkKind, state: LinkState, signal?: AbortSignal) =>
      api.request<LinkRow[]>(`${S}/links`, { query: { kind, state }, signal }),
    setSyncLink: (kind: LinkKind, id: string, featureId: string | null) =>
      api.request<undefined>(`${S}/links/${kind}/${encodeURIComponent(id)}`, {
        method: "PUT",
        body: { feature_id: featureId },
      }),
    dismissSyncLink: (kind: LinkKind, id: string, featureId: string) =>
      api.request<undefined>(
        `${S}/links/${kind}/${encodeURIComponent(id)}/dismiss`,
        {
          method: "POST",
          body: { feature_id: featureId },
        },
      ),
  };
}
