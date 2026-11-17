import type { ApiClient } from "./api";
import type { Download } from "./layersApi";

/**
 * OS12 (docs/phase-os12/design-os12.md): the unit activity log, one sheet per unit and intervention in the ICS-214
 * style. The sheet is read from what the mission already holds (the vehicles' times, the mission's timeline, the
 * team's notes, the crew check); only the leader's lines and his confirmation are kept apart. The room reads it in
 * the mission and in the crisis axis, prints it and reminds the leader; the leader completes and signs it in the
 * staff app.
 */

export type UnitLogState = "draft" | "review" | "confirmed";
export type UnitLogSource = "vehicle" | "mission" | "sitrep" | "par" | "leader";

export interface UnitLogSummary {
  incident_id: string;
  incident_title: string;
  unit_id: string;
  unit: string;
  leader: string | null;
  vehicles: string[];
  people: number;
  lines: number;
  state: UnitLogState;
  since: string;
  until: string | null;
  confirmed_at: string | null;
  reminded_at: string | null;
  assignment_id: string;
  assignment_ids: string[];
}

export interface UnitLogPerson {
  name: string;
  rank: string | null;
  function: string | null;
  vehicle: string | null;
  since: string | null;
  until: string | null;
}

export interface UnitLogVehicle {
  assignment_id: string;
  label: string;
  kind: string;
  kind_label: string;
  status: string;
  since: string;
  until: string | null;
  distance_km: number | null;
  used: string[];
}

export interface UnitLogLine {
  key: string;
  at: string;
  source: UnitLogSource;
  text: string;
  kind: string | null;
  corrects: string | null;
  about: string[];
  author: string | null;
  after_confirm: boolean;
}

export interface UnitLogSheet {
  incident_id: string;
  incident_title: string;
  incident_number: string;
  place: string | null;
  axis_id: string | null;
  axis_name: string | null;
  unit_id: string;
  unit: string;
  leader: string | null;
  since: string;
  until: string | null;
  people: UnitLogPerson[];
  vehicles: UnitLogVehicle[];
  lines: UnitLogLine[];
  state: UnitLogState;
  confirmation: { at: string; by_name: string | null; digest: string; signature: string | null } | null;
  reminded_at: string | null;
  addenda: UnitLogLine[];
  can_add: boolean;
  can_confirm: boolean;
}

export const UNIT_LOG_TONE: Record<UnitLogState, string> = { draft: "slate", review: "amber", confirmed: "green" };
export const SOURCE_TONE: Record<UnitLogSource, string> = {
  vehicle: "sky",
  mission: "slate",
  sitrep: "purple",
  par: "amber",
  leader: "green",
};

const enc = encodeURIComponent;
const incident = (id: string) => `/api/v1/staff/incidents/${enc(id)}/unit-logs`;
const axis = (id: string) => `/api/v1/staff/crisis/axes/${enc(id)}/unit-logs`;

async function pdf(api: ApiClient, path: string, query: Record<string, string | undefined>, fallback: string): Promise<Download> {
  const response = await api.requestRaw(path, { accept: "application/pdf", query: { ...query, format: "pdf" } });
  const match = /filename="([^"]+)"/.exec(response.headers.get("Content-Disposition") ?? "");
  return { blob: await response.blob(), filename: match?.[1] ?? fallback };
}

export const unitLogKeys = {
  all: ["unit-log"] as const,
  incident: (id: string) => ["unit-log", "incident", id] as const,
  sheet: (incidentId: string, unitId: string) => ["unit-log", "sheet", incidentId, unitId] as const,
  axis: (id: string) => ["unit-log", "axis", id] as const,
};

export function unitLogApi(api: ApiClient) {
  return {
    unitLogs: (incidentId: string, signal?: AbortSignal) => api.request<UnitLogSummary[]>(incident(incidentId), { signal }),
    unitLog: (incidentId: string, unitId: string, signal?: AbortSignal) =>
      api.request<UnitLogSheet>(`${incident(incidentId)}/${enc(unitId)}`, { signal }),
    unitLogPrint: (incidentId: string, unitId: string) =>
      pdf(api, `${incident(incidentId)}/${enc(unitId)}/print`, {}, "unit-log.pdf"),
    unitLogRemind: (incidentId: string, unitId: string) =>
      api.request<UnitLogSummary>(`${incident(incidentId)}/${enc(unitId)}/remind`, { method: "POST" }),
    axisUnitLogs: (axisId: string, signal?: AbortSignal) => api.request<UnitLogSummary[]>(axis(axisId), { signal }),
    axisUnitLogsPrint: (axisId: string, incidentId?: string) =>
      pdf(api, `${axis(axisId)}/print`, { incident_id: incidentId }, "unit-logs.pdf"),
  };
}

/** The lines of a sheet in the order of the day, a correction kept under the line it corrects. */
export function correctionsOf(lines: readonly UnitLogLine[]): Map<string, UnitLogLine[]> {
  const out = new Map<string, UnitLogLine[]>();
  for (const l of lines) {
    if (!l.corrects) continue;
    out.set(l.corrects, [...(out.get(l.corrects) ?? []), l]);
  }
  return out;
}

/** The counts the axis tab shows above its table. */
export function unitLogCounts(items: readonly UnitLogSummary[]): Record<UnitLogState | "units" | "people", number> {
  const out = { units: items.length, people: 0, draft: 0, review: 0, confirmed: 0 };
  for (const s of items) {
    out[s.state] += 1;
    out.people += s.people;
  }
  return out;
}
