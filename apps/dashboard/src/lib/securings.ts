import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import type { MapPoi } from "../components/MapView";
import { useServices } from "../context/services";
import type { ApiClient } from "./api";
import type { Download } from "./layersApi";

/**
 * OS21 (docs/phase-os21/design-os21.md): the room's securings, a tab «التأمينات» of the programmes in two halves
 * (running, closed). A preventive presence, a drill, an awareness seminar or a special type; a presence upgraded to a
 * large event keeps its name with «(تظاهرة كبرى)». Resources linked to posts without conflicts, the commander's log
 * and signed report from the staff app, the room's approval, a closure frozen with its digest (the PDF with a QR).
 * Each room sees its gouvernorat; the central room every gouvernorat or the ones it chose.
 */

export type SecuringFamily = "presence" | "drill" | "seminar" | "special";
export type SecuringBase = "presence" | "drill" | "seminar";
export type SecuringLevel = "normal" | "major";
export type SecuringStatus = "planned" | "running" | "closed" | "cancelled";
export type LevelReason = "attendance" | "value" | "vip" | "broadcast" | "risk";
export type CaseKind = "malaise" | "injury" | "fall" | "burn" | "crush" | "lost_child" | "other";
export type ReportState = "draft" | "signed" | "returned" | "approved";
export type LessonKind = "worked" | "improve" | "share" | "recommendation";
export type LessonStatus = "open" | "in_progress" | "done" | "dropped";
export type LogKind =
  | "arrival"
  | "away"
  | "back"
  | "attendance"
  | "incident"
  | "support"
  | "par"
  | "note"
  | "alert"
  | "level"
  | "status";

export const LEVEL_REASONS: LevelReason[] = ["attendance", "value", "vip", "broadcast", "risk"];
export const LESSON_KINDS: LessonKind[] = ["worked", "improve", "share", "recommendation"];
export const LESSON_STATUSES: LessonStatus[] = ["open", "in_progress", "done", "dropped"];

/** The recommendations neither done nor dropped: closing over them takes the room agent's reason (Yamen 2026-11-19). */
export function pendingRecommendations(lessons: SecuringLesson[]): SecuringLesson[] {
  return lessons.filter((l) => l.kind === "recommendation" && (l.status === "open" || l.status === "in_progress"));
}

export interface FieldSpec {
  key: string;
  label: string;
  kind: "text" | "number" | "date" | "line" | "point";
}

export interface SecuringType {
  id: string;
  key: string;
  base: SecuringBase;
  family: SecuringFamily;
  builtin: boolean;
  names: [string, string, string];
  color: string;
  icon: string;
  fields: FieldSpec[];
  secret: boolean;
  active: boolean;
  gouvernorat_code: number | null;
}

export interface SecuringSummary {
  id: string;
  ref: string;
  type_key: string;
  family: SecuringFamily;
  base: SecuringBase;
  label: string;
  color: string;
  icon: string;
  level: SecuringLevel;
  title: string;
  gouvernorat_code: number;
  extra_gouvernorats: number[];
  place_name: string;
  lat: number | null;
  lon: number | null;
  org: { id: string; name: string } | null;
  source: "room" | "declaration" | "request";
  starts_at: string;
  ends_at: string;
  attendance: number | null;
  commander_name: string | null;
  status: SecuringStatus;
  resources: number;
  cases: number;
  report_state: ReportState | null;
  closed_at: string | null;
  closure_digest: string | null;
  closed_by_name: string | null;
  closed_by_number: string | null;
}

export interface SecuringResource {
  id: string;
  kind: "agent" | "vehicle";
  ref_id: string;
  label: string;
  post: string;
  starts_at: string;
  ends_at: string;
  arrived_at: string | null;
  away: boolean;
  away_count: number;
  lat: number | null;
  lon: number | null;
  position_at: string | null;
}

export interface SecuringDocument {
  id: string;
  name: string;
  content_type: string;
  size: number;
  digest: string;
  visibility: "room" | "commander";
  created_by_name: string | null;
  created_at: string;
}

export interface SecuringCase {
  id: string;
  at: string;
  kind: CaseKind;
  severity: number;
  count: number;
  post: string;
  note: string | null;
  outcome: "treated" | "evacuated" | "refused";
  incident_id: string | null;
  author_name: string | null;
}

export interface SecuringLogLine {
  id: string;
  at: string;
  kind: LogKind;
  text: string | null;
  resource_id: string | null;
  figure: number | null;
  source: "commander" | "room" | "system";
  author_name: string | null;
}

export interface SecuringReport {
  state: ReportState;
  narrative: string;
  difficulties: string;
  recommendations: string;
  attendance: number | null;
  photos: number;
  signed_at: string | null;
  signed_by_name: string | null;
  digest: string | null;
  returned_note: string | null;
  reviewed_at: string | null;
  reviewed_by_name: string | null;
}

export interface SecuringLesson {
  id: string;
  securing_id: string;
  kind: LessonKind;
  text: string;
  owner: string | null;
  due_on: string | null;
  status: LessonStatus;
  proof: string | null;
  overdue: boolean;
  created_by_name: string | null;
  updated_at: string;
}

export interface SecuringDetail extends SecuringSummary {
  description: string;
  fields: Record<string, unknown>;
  level_reasons: LevelReason[];
  level_note: string | null;
  level_by_name: string | null;
  level_at: string | null;
  case_threshold: number;
  commander_subject: string | null;
  resource_list: SecuringResource[];
  documents: SecuringDocument[];
  case_list: SecuringCase[];
  log: SecuringLogLine[];
  report: SecuringReport | null;
  lessons: SecuringLesson[];
  cancel_reason: string | null;
  pending_reason: string | null;
  pending_count: number;
  /** Self-audit item 10: the programme's activity this securing is (null: no programme covers its day yet). */
  activity?: { item_id: string; period_id: string; on_date: string; status: string } | null;
  can: { edit: boolean; upgrade: boolean; close: boolean; review: boolean; lessons: boolean };
}

export interface SecuringScope {
  national: boolean;
  gouvernorats: number[] | null;
  granted: number[];
}

export interface SecuringsList {
  items: SecuringSummary[];
  types: SecuringType[];
  can_create: boolean;
  can_types: boolean;
  scope: SecuringScope;
}

export interface Conflict {
  reason: "securing" | "intervention" | "maintenance" | "unavailable";
  detail: string;
}

export interface Candidate {
  kind: "agent" | "vehicle";
  id: string;
  label: string;
  detail: string;
  linked: boolean;
  conflicts: Conflict[];
}

export interface Commander {
  subject: string;
  name: string | null;
  vehicle: string | null;
}

export interface Compliance {
  gouvernorat_code: number;
  securings: number;
  major: number;
  resources: number;
  on_post: number;
  on_time_pct: number | null;
  staying_pct: number | null;
  reports_on_time_pct: number | null;
  par_checks: number;
  late: number;
  away_now: number;
}

export interface NationalView {
  scope: SecuringScope;
  major_running: SecuringSummary[];
  running: number;
  planned: number;
  compliance: Compliance[];
}

export interface Disclosure {
  id: string;
  viewer: string;
  gouvernorat_code: number | null;
  kind: "selection" | "grant";
  opened_by_name: string | null;
  opened_at: string;
  closed_at: string | null;
  closed_by_name: string | null;
  close_reason: string | null;
}

export interface Suggestion {
  agents: number;
  ambulances: number;
  fire_vehicles: number;
  first_aid_posts: number;
  basis: string;
  simulated: boolean;
  similar_lessons: SecuringLesson[];
}

export interface OrgSecurings {
  items: SecuringSummary[];
  open_recommendations: SecuringLesson[];
}

export interface SecuringBody {
  type_key: string;
  title: string;
  description?: string;
  gouvernorat_code?: number | null;
  place_name?: string;
  lat?: number | null;
  lon?: number | null;
  org_id?: string | null;
  starts_at: string;
  ends_at: string;
  attendance?: number | null;
  commander_subject?: string | null;
  commander_name?: string | null;
  fields?: Record<string, unknown>;
  case_threshold?: number;
}

export interface TypeBody {
  key: string;
  base: SecuringBase;
  name_ar: string;
  name_fr?: string;
  name_en?: string;
  color?: string;
  icon?: string;
  fields?: FieldSpec[];
  secret?: boolean;
}

const X = "/api/v1/staff/securings";
const enc = encodeURIComponent;
const one = (id: string) => `${X}/${enc(id)}`;

export const securingKeys = {
  all: ["securings"] as const,
  list: (half: "current" | "closed") => ["securings", "list", half] as const,
  closed: ["securings", "closed"] as const,
  one: (id: string) => ["securings", "one", id] as const,
  candidates: (id: string) => ["securings", "candidates", id] as const,
  commanders: (id: string) => ["securings", "commanders", id] as const,
  suggestion: (id: string) => ["securings", "suggestion", id] as const,
  national: ["securings", "national"] as const,
  disclosures: ["securings", "disclosures"] as const,
  map: ["securings", "map"] as const,
  org: (id: string) => ["securings", "org", id] as const,
};

interface LayerFeature {
  type: "Feature";
  geometry: { type: "Point"; coordinates: [number, number] };
  properties: Record<string, string | number | null>;
}

export function securingsApi(api: ApiClient) {
  return {
    securings: (half: "current" | "closed", signal?: AbortSignal) =>
      api.request<SecuringsList>(X, { signal, query: { half } }),
    closedSecurings: (signal?: AbortSignal) => api.request<SecuringSummary[]>(`${X}/closed`, { signal }),
    securing: (id: string, signal?: AbortSignal) => api.request<SecuringDetail>(one(id), { signal }),
    createSecuring: (body: SecuringBody) => api.request<SecuringDetail>(X, { method: "POST", body }),
    securingFromActivity: (activityId: string) =>
      api.request<SecuringDetail>(`${X}/from-activity/${enc(activityId)}`, { method: "POST" }),
    patchSecuring: (id: string, body: Partial<SecuringBody>) =>
      api.request<SecuringDetail>(one(id), { method: "PATCH", body }),
    setSecuringLevel: (id: string, body: { level: SecuringLevel; reasons: LevelReason[]; note: string }) =>
      api.request<SecuringDetail>(`${one(id)}/level`, { method: "POST", body }),
    startSecuring: (id: string) => api.request<SecuringDetail>(`${one(id)}/start`, { method: "POST" }),
    cancelSecuring: (id: string, reason: string) =>
      api.request<SecuringDetail>(`${one(id)}/cancel`, { method: "POST", body: { reason } }),
    securingCandidates: (id: string, signal?: AbortSignal) =>
      api.request<Candidate[]>(`${one(id)}/candidates`, { signal }),
    securingCommanders: (id: string, signal?: AbortSignal) =>
      api.request<Commander[]>(`${one(id)}/commanders`, { signal }),
    linkSecuringResource: (
      id: string,
      body: { kind: "agent" | "vehicle"; id: string; post?: string; override_reason?: string },
    ) => api.request<SecuringDetail>(`${one(id)}/resources`, { method: "POST", body }),
    unlinkSecuringResource: (id: string, linkId: string) =>
      api.request<SecuringDetail>(`${one(id)}/resources/${enc(linkId)}`, { method: "DELETE" }),
    addSecuringDocument: (id: string, file: File, visibility: "room" | "commander") =>
      api.request<SecuringDetail>(`${one(id)}/documents`, {
        method: "POST",
        query: { name: file.name.slice(0, 160), visibility },
        rawBody: file,
        rawType: file.type || "application/octet-stream",
      }),
    securingDocumentUrl: (id: string, docId: string) =>
      api.request<{ url: string }>(`${one(id)}/documents/${enc(docId)}`),
    deleteSecuringDocument: (id: string, docId: string) =>
      api.request<SecuringDetail>(`${one(id)}/documents/${enc(docId)}`, { method: "DELETE" }),
    securingNote: (id: string, text: string) =>
      api.request<SecuringDetail>(`${one(id)}/notes`, {
        method: "POST",
        body: { client_id: crypto.randomUUID(), at: new Date().toISOString(), kind: "note", text },
      }),
    convertSecuringCase: (id: string, caseId: string) =>
      api.request<{ incident_id: string; report_id: string; hospitals: unknown[] }>(
        `${one(id)}/cases/${enc(caseId)}/convert`,
        { method: "POST" },
      ),
    approveSecuringReport: (id: string) =>
      api.request<SecuringDetail>(`${one(id)}/report/approve`, { method: "POST" }),
    returnSecuringReport: (id: string, note: string) =>
      api.request<SecuringDetail>(`${one(id)}/report/return`, { method: "POST", body: { note } }),
    closeSecuring: (id: string, summary: string, pendingReason = "") =>
      api.request<SecuringDetail>(`${one(id)}/close`, { method: "POST", body: { summary, pending_reason: pendingReason } }),
    securingClosure: async (id: string, ref: string): Promise<Download> => {
      const response = await api.requestRaw(`${one(id)}/closure`, { accept: "application/pdf", query: { format: "pdf" } });
      return { blob: await response.blob(), filename: `${ref}.pdf` };
    },
    addSecuringLesson: (
      id: string,
      body: { kind: LessonKind; text: string; owner?: string | null; due_on?: string | null },
    ) => api.request<SecuringDetail>(`${one(id)}/lessons`, { method: "POST", body }),
    patchSecuringLesson: (
      id: string,
      lessonId: string,
      body: { status?: LessonStatus; proof?: string; owner?: string; due_on?: string },
    ) => api.request<SecuringDetail>(`${one(id)}/lessons/${enc(lessonId)}`, { method: "PATCH", body }),
    securingSuggestion: (id: string, signal?: AbortSignal) =>
      api.request<Suggestion>(`${one(id)}/suggestion`, { signal }),
    securingTypes: (signal?: AbortSignal) => api.request<SecuringType[]>(`${X}/types`, { signal }),
    createSecuringType: (body: TypeBody) => api.request<SecuringType>(`${X}/types`, { method: "POST", body }),
    patchSecuringType: (typeId: string, body: Partial<TypeBody> & { active?: boolean }) =>
      api.request<SecuringType>(`${X}/types/${enc(typeId)}`, { method: "PATCH", body }),
    securingsNational: (signal?: AbortSignal) => api.request<NationalView>(`${X}/national`, { signal }),
    setSecuringScope: (gouvernorats: number[] | null) =>
      api.request<SecuringScope>(`${X}/scope`, { method: "PUT", body: { gouvernorats } }),
    securingDisclosures: (signal?: AbortSignal) => api.request<Disclosure[]>(`${X}/disclosures`, { signal }),
    grantSecuringDisclosure: (viewer: string, gouvernorat: number) =>
      api.request<Disclosure[]>(`${X}/disclosures`, {
        method: "POST",
        body: { viewer, gouvernorat_code: gouvernorat },
      }),
    revokeSecuringDisclosure: (id: string, reason: string) =>
      api.request<Disclosure[]>(`${X}/disclosures/${enc(id)}/revoke`, { method: "POST", body: { reason } }),
    securingsMap: (signal?: AbortSignal) =>
      api.request<{ type: "FeatureCollection"; features: LayerFeature[] }>(`${X}/map`, { signal }),
    orgSecurings: (orgId: string, signal?: AbortSignal) =>
      api.request<OrgSecurings>(`${X}/by-org/${enc(orgId)}`, { signal }),
  };
}

/** Who reads the securings: the operations rooms, the field commanders' managers, the committees, the administrator. */
export function readsSecurings(roles: readonly string[]): boolean {
  return roles.some((r) =>
    ["operator", "ops_manager", "field_commander", "local_committee", "central_committee", "sysadmin"].includes(r),
  );
}

const SHIELD = "M12 2 4 5v6c0 5 3.4 9.7 8 11 4.6-1.3 8-6 8-11V5z";
const TRUCK = "M3 6h11v9H3zM14 9h4l3 3v3h-7zM6 18a2 2 0 1 0 0-4 2 2 0 0 0 0 4zm11 0a2 2 0 1 0 0-4 2 2 0 0 0 0 4z";
export const COLOURS: Record<string, string> = {
  teal: "#0F766E",
  amber: "#B45309",
  violet: "#6D28D9",
  purple: "#6D28D9",
  slate: "#475569",
  navy: "#1E3A8A",
  red: "#B3121A",
  green: "#15803D",
  sky: "#0369A1",
  orange: "#C2410C",
  pink: "#BE185D",
};

/** The «securings» layer of the interactive map: running and planned only, with their vehicles' last positions. */
export function useSecuringsLayer(enabled: boolean): { pois: MapPoi[]; isError: boolean } {
  const { api } = useServices();
  const { t } = useTranslation();
  const q = useQuery({ queryKey: securingKeys.map, enabled, refetchInterval: 60_000, queryFn: ({ signal }) => api.securingsMap(signal) });
  return useMemo(() => {
    const features = enabled && q.data ? q.data.features : [];
    return {
      isError: q.isError,
      pois: features.map((f, i) => {
        const p = f.properties;
        const [lon, lat] = f.geometry.coordinates;
        if (p.kind === "resource") {
          return {
            id: `securing-res-${String(p.securing_id)}-${i}`,
            lon,
            lat,
            kind: "place" as const,
            title: String(p.label),
            subtitle: p.post ? String(p.post) : t("securings.map.resource"),
            iconPath: TRUCK,
            colour: COLOURS.slate,
          };
        }
        return {
          id: `securing-${String(p.id)}`,
          lon,
          lat,
          kind: "place" as const,
          title: String(p.title),
          subtitle: `${String(p.label)} · ${t(`securings.status.${String(p.status)}`)}`,
          href: `/programmes/securings?open=${String(p.id)}`,
          iconPath: SHIELD,
          colour: COLOURS[String(p.color)] ?? COLOURS.teal,
          details: [t("securings.map.counts", { resources: Number(p.resources), cases: Number(p.cases) })],
        };
      }),
    };
  }, [enabled, q.data, q.isError, t]);
}
