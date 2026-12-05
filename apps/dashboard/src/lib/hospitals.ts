import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import type { MapPoi } from "../components/MapView";
import { useServices } from "../context/services";
import type { ApiClient } from "./api";

/**
 * OS5 (Yamen 2026-11-17): hospital capacity, shelters and the health crisis, in the screens that already exist.
 * The health institutions are institutions like the others: they stay in «المؤسسات», and the system administrator
 * may single their kind out as its own entry of the main menu (the same page, filtered). Their accounts, nominative
 * lists and what the portal sends to the field survey are tabs of that page; the live capacity is the tab «الطاقة
 * والإيواء» of a crisis axis, and the layer «طاقة المستشفيات» of the interactive map.
 */

export type ErStatus = "normal" | "saturated" | "closed";
export type AccountState = "pending" | "active" | "refused" | "suspended";

export interface KindItem {
  kind: string;
  shown: boolean;
  in_menu: boolean;
  sort: number;
  label_ar: string | null;
  label_fr: string | null;
  label_en: string | null;
  icon: string | null;
  orgs: number;
}

export interface KindMenu {
  shown: boolean;
  kinds: KindItem[];
}

export type KindPatch = Partial<Pick<KindItem, "shown" | "in_menu" | "sort" | "label_ar" | "label_fr" | "label_en" | "icon">>;

export interface AccountRequest {
  id: string;
  full_name: string;
  phone: string | null;
  title: string;
  org_id: string | null;
  org_name: string | null;
  source: "app" | "portal";
  status: AccountState;
  role: string | null;
  can_card: boolean;
  can_capacity: boolean;
  can_delete: boolean;
  reason: string | null;
  decided_by_name: string | null;
  decided_at: string | null;
  created_at: string;
  on_list: boolean | null;
}

export interface ActivateInput {
  org_id: string;
  role: "admin" | "editor" | "viewer";
  can_card: boolean;
  can_capacity: boolean;
  can_delete: boolean;
}

export interface HealthOrg {
  id: string;
  name: string;
  status: string;
  gouvernorat_code: number | null;
  hospitals: number;
  members: number;
  has_list: boolean;
}

export interface NominalEntry {
  name: string;
  title: string;
  phone: string | null;
  account: "active" | "pending" | "none" | "suspended";
}

export interface NominalList {
  id: string;
  org_id: string;
  org_name: string;
  director_name: string;
  sent_on: string;
  source: string;
  recorded_by_name: string | null;
  created_at: string;
  entries: NominalEntry[];
}

export interface Proposal {
  id: string;
  kind: "new" | "location" | "delete" | "card";
  org_id: string;
  org_name: string;
  hospital_id: string | null;
  hospital_name: string | null;
  name: string | null;
  lat: number | null;
  lon: number | null;
  note: string | null;
  status: "open" | "accepted" | "refused";
  decided_by_name: string | null;
  decided_at: string | null;
  created_at: string;
}

export interface Specialty {
  id: string;
  name: string;
  hospitals: number;
}

export interface Live {
  er_status: ErStatus;
  beds_free: Record<string, number>;
  note: string | null;
  at: string;
  by_name: string | null;
  stale: boolean;
  oxygen_days?: number | null;
  occupancy?: number | null;
}

export interface Hospital {
  id: string;
  feature_id: string;
  org_id: string;
  name: string;
  category: string;
  gouvernorat_code: number | null;
  lat: number;
  lon: number;
  er_phone: string | null;
  beds_total: Record<string, number>;
  complete: number;
  simulated: boolean;
  live: Live | null;
}

export interface Activation {
  id: string;
  axis_id: string;
  gouvernorats: number[];
  health: boolean;
  activated_by_name: string | null;
  activated_at: string;
  stopped_at: string | null;
}

export interface GouvernoratLine {
  code: number;
  name: string;
  hospitals: number;
  reported: number;
  stale: number;
  saturated: number;
  closed: number;
  beds_free: Record<string, number>;
  beds_total: Record<string, number>;
  occupancy: number | null;
  level: "ok" | "warning" | "saturated" | "unknown";
  oxygen_low: number;
}

export interface Transport {
  id: string;
  kind: string;
  hospital_id: string;
  hospital_name: string;
  to_hospital_name: string | null;
  patients: number | null;
  detail: string | null;
  status: "open" | "accepted" | "done" | "refused";
  created_by_name: string | null;
  created_at: string;
  decided_by_name: string | null;
}

export interface AxisCapacity {
  axis_id: string;
  axis_kind: string;
  health: boolean;
  can_manage: boolean;
  activation: Activation | null;
  gouvernorats: GouvernoratLine[];
  hospitals: Hospital[];
  alerts: { hospital_id: string; hospital: string; gouvernorat_code: number | null; kind: "closed" | "saturated" | "stale" | "oxygen" | "occupancy"; at: string | null }[];
  suggestions: { source: number; source_name: string; target: number; target_name: string; source_occupancy: number; target_occupancy: number }[];
  oxygen_priority: Hospital[];
  days: { day: string; occupancy: number | null; admissions: number; discharges: number }[];
  /** Report 16 (ز2): recorded as transported (by triage), plus a choice not yet followed by a transport. */
  casualties: {
    hospital: string;
    feature_id: string;
    count: number;
    transported?: number;
    by_triage?: Record<string, number>;
  }[];
  shelters: { id: string; kind: "shelter" | "isolation"; name: string; capacity: number; occupants: number; updated_at: string }[];
  transports: Transport[];
}

export interface MapHospital {
  id: string;
  feature_id: string;
  name: string;
  lat: number;
  lon: number;
  gouvernorat_code: number | null;
  category: string;
  er_phone: string | null;
  beds_total: Record<string, number>;
  complete: number;
  er_status: ErStatus | null;
  beds_free: Record<string, number>;
  stale: boolean;
  at: string | null;
  in_axis: boolean;
  simulated: boolean;
}

const S = "/api/v1/staff";
const enc = encodeURIComponent;

export function hospitalsApi(api: ApiClient) {
  return {
    menuKinds: (signal?: AbortSignal) => api.request<KindItem[]>(`${S}/org-kinds/menu`, { signal }),
    orgKinds: (signal?: AbortSignal) => api.request<KindMenu>(`${S}/features/org-kinds`, { signal }),
    patchOrgKind: (kind: string, body: KindPatch) =>
      api.request<KindMenu>(`${S}/features/org-kinds/${enc(kind)}`, { method: "PATCH", body }),
    setKindMenu: (shown: boolean) => api.request<KindMenu>(`${S}/features/org-kinds/menu`, { method: "PUT", body: { shown } }),
    hospitalAccounts: (state: AccountState, signal?: AbortSignal) =>
      api.request<AccountRequest[]>(`${S}/hospital-accounts`, { query: { state }, signal }),
    activateAccount: (id: string, body: ActivateInput) =>
      api.request<AccountRequest>(`${S}/hospital-accounts/${enc(id)}/activate`, { method: "POST", body }),
    refuseAccount: (id: string, reason: string) =>
      api.request<AccountRequest>(`${S}/hospital-accounts/${enc(id)}/refuse`, { method: "POST", body: { reason } }),
    suspendAccount: (id: string, reason: string) =>
      api.request<AccountRequest>(`${S}/hospital-accounts/${enc(id)}/suspend`, { method: "POST", body: { reason } }),
    healthOrgs: (signal?: AbortSignal) => api.request<HealthOrg[]>(`${S}/hospital-accounts/orgs`, { signal }),
    nominalList: (orgId: string, signal?: AbortSignal) =>
      api.request<NominalList | null>(`${S}/hospital-accounts/orgs/${enc(orgId)}/list`, { signal }),
    hospitalProposals: (state: "open" | "accepted" | "refused", signal?: AbortSignal) =>
      api.request<Proposal[]>(`${S}/hospital-accounts/proposals`, { query: { state }, signal }),
    decideProposal: (id: string, accept: boolean, note?: string) =>
      api.request<Proposal>(`${S}/hospital-accounts/proposals/${enc(id)}/decide`, { method: "POST", body: { accept, note } }),
    hospitalSpecialties: (signal?: AbortSignal) => api.request<Specialty[]>(`${S}/hospital-accounts/specialties`, { signal }),
    mergeSpecialty: (id: string, into: string) =>
      api.request<null>(`${S}/hospital-accounts/specialties/${enc(id)}/merge`, { method: "POST", body: { into } }),
    axisCapacity: (axisId: string, signal?: AbortSignal) =>
      api.request<AxisCapacity>(`${S}/crisis/axes/${enc(axisId)}/capacity`, { signal }),
    activateCapacity: (axisId: string, gouvernorats: number[]) =>
      api.request<AxisCapacity>(`${S}/crisis/axes/${enc(axisId)}/capacity/activate`, { method: "POST", body: { gouvernorats } }),
    stopCapacity: (axisId: string) => api.request<AxisCapacity>(`${S}/crisis/axes/${enc(axisId)}/capacity/stop`, { method: "POST" }),
    decideTransport: (axisId: string, id: string, status: "accepted" | "done" | "refused") =>
      api.request<Transport>(`${S}/crisis/axes/${enc(axisId)}/capacity/transports/${enc(id)}`, { method: "POST", body: { status } }),
    hospitalsMap: (signal?: AbortSignal) => api.request<MapHospital[]>(`${S}/hospital-capacity/map`, { signal }),
  };
}

export const hospitalKeys = {
  menuKinds: ["org-kinds", "menu"] as const,
  orgKinds: ["org-kinds", "admin"] as const,
  accounts: (state: AccountState) => ["hospital-accounts", state] as const,
  accountsAll: ["hospital-accounts"] as const,
  healthOrgs: ["hospital-accounts", "orgs"] as const,
  nominalList: (orgId: string) => ["hospital-accounts", "list", orgId] as const,
  proposals: (state: string) => ["hospital-proposals", state] as const,
  proposalsAll: ["hospital-proposals"] as const,
  specialties: ["hospital-specialties"] as const,
  axisCapacity: (axisId: string) => ["axis-capacity", axisId] as const,
  map: ["hospital-capacity-map"] as const,
};

/** A hospital's marker colour on the map: its emergency room inside an activated axis, grey when not updated. */
export function erTone(h: Pick<MapHospital, "er_status" | "in_axis" | "stale">): "ok" | "warn" | "danger" | "neutral" {
  if (!h.in_axis || !h.er_status || h.stale) return "neutral";
  return h.er_status === "closed" ? "danger" : h.er_status === "saturated" ? "warn" : "ok";
}

const ER_COLOURS = { ok: "#188038", warn: "#F08C00", danger: "#D7141A", neutral: "#5B6478" } as const;
// Cross (hospital), the same shape on every map.
const CROSS = "M9 3h6v6h6v6h-6v6H9v-6H3V9h6z";

/** The roles that read the layer «طاقة المستشفيات» (the API's own rule). */
export function readsHospitalLayer(roles: readonly string[]): boolean {
  return ["operator", "ops_manager", "field_commander", "governor", "minister"].some((r) => roles.includes(r));
}

/** The optional layer «طاقة المستشفيات» of the interactive map: every card, the ER status in an activated axis. */
export function useHospitalCapacityLayer(enabled: boolean): { pois: MapPoi[]; isError: boolean } {
  const { api } = useServices();
  const { t } = useTranslation();
  const q = useQuery({ queryKey: hospitalKeys.map, enabled, queryFn: ({ signal }) => api.hospitalsMap(signal) });
  return useMemo(() => {
    const items = enabled && Array.isArray(q.data) ? q.data : [];
    return {
      isError: q.isError,
      pois: items.map((h) => {
        const status = h.in_axis && h.er_status ? t(`hospitals.er.${h.er_status}`) : t("hospitals.noLive");
        return {
          id: `hospital-${h.id}`,
          lon: h.lon,
          lat: h.lat,
          kind: "place" as const,
          title: h.simulated ? `${h.name} [SIM]` : h.name,
          subtitle: h.stale && h.in_axis ? `${status} · ${t("hospitals.stale")}` : status,
          iconPath: CROSS,
          colour: ER_COLOURS[erTone(h)],
          details: [
            ...(h.er_phone ? [`${t("hospitals.erPhone")}: ${h.er_phone}`] : []),
            t("hospitals.complete", { n: h.complete }),
          ],
        };
      }),
    };
  }, [enabled, q.data, q.isError, t]);
}
