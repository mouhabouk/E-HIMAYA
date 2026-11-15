/**
 * OS1: the alerts also as OASIS CAP 1.2 XML (docs/phase-os1/design-os1.md). The system administrator shows or hides
 * the whole export (setting `alerts.cap`, off by default); the room reads what was built for each alert and beach
 * alert; nothing is ever sent from here.
 */
import { useCan } from "./features";
import { useQuery } from "@tanstack/react-query";
import type { ApiClient } from "./api";
import { useServices } from "../context/services";
import type { Localized } from "./opsTypes";
import { settingOf, usePlatformSettings } from "./phase9";

export const CAP_SETTING = "alerts.cap";
export const CAP_URGENCIES = ["Immediate", "Expected", "Future"] as const;
export const CAP_CERTAINTIES = ["Observed", "Likely", "Possible"] as const;
export const CAP_RESPONSES = [
  "Shelter",
  "Evacuate",
  "Prepare",
  "Execute",
  "Avoid",
  "Monitor",
  "Assess",
  "None",
] as const;
export type CapUrgency = (typeof CAP_URGENCIES)[number];
export type CapCertainty = (typeof CAP_CERTAINTIES)[number];
export type CapResponse = (typeof CAP_RESPONSES)[number];
export type CapMsgType = "Alert" | "Update" | "Cancel";

export interface CapRef {
  identifier: string;
  msg_type: CapMsgType;
  status: "Actual" | "Test";
  sent: string;
  expires: string;
}

export interface CapVersion extends CapRef {
  xml: string;
}

export interface CapSide {
  enabled: boolean;
  public: boolean;
  exportable: boolean;
  proposed: {
    urgency: CapUrgency;
    certainty: CapCertainty;
    response: CapResponse;
  } | null;
  items: CapVersion[];
}

export interface CapNames {
  ar: string;
  fr: string;
  en: string;
}

export interface CapSettings {
  public: boolean;
  approval_ref: string | null;
  approval_date: string | null;
  status: "Actual" | "Test";
  sender: string;
  sender_name: CapNames;
  contact: string;
  web: string | null;
  weather_authority: CapNames;
  coastal: boolean;
  beach_radius_km: number;
}

export interface CapPartner {
  id: string;
  name: string;
  key_last4: string;
  created_by: string | null;
  created_at: string;
  revoked_at: string | null;
  last_read_at: string | null;
}

export interface CapPartnerCreated extends CapPartner {
  key: string;
}

export const emptyInstruction = (): Localized => ({ ar: "", fr: "", en: "" });

const enc = encodeURIComponent;

export function capApi(api: ApiClient) {
  const P = "/api/v1/staff/settings/cap/partners";
  return {
    messageCap: (id: string, signal?: AbortSignal) =>
      api.request<CapSide>(`/api/v1/staff/notifications/${enc(id)}/cap`, {
        signal,
      }),
    beachCap: (id: string, signal?: AbortSignal) =>
      api.request<CapVersion[]>(`/api/v1/staff/coastal/alerts/${enc(id)}/cap`, {
        signal,
      }),
    capPartners: (signal?: AbortSignal) => api.request<{ items: CapPartner[] }>(P, { signal }).then((b) => b.items),
    addCapPartner: (name: string) => api.request<CapPartnerCreated>(P, { method: "POST", body: { name } }),
    revokeCapPartner: (id: string) => api.request<CapPartner>(`${P}/${enc(id)}/revoke`, { method: "POST" }),
  };
}

export const capKeys = {
  message: (id: string) => ["cap", "message", id] as const,
  beach: (id: string) => ["cap", "beach", id] as const,
  partners: ["cap", "partners"] as const,
};

/** The administrator's setting as the dashboard reads it (any staff member reads the national settings). */
export function useCapSettings(): CapSettings | null {
  const query = usePlatformSettings();
  const value = settingOf(query.data, CAP_SETTING)?.value as CapSettings | undefined;
  return value ?? null;
}

/** Shown or stopped by the administrator as the axis «idea.cap» on the permissions page (2026-11-16). */
export function useCapEnabled(): boolean {
  return useCan("notifications.cap", true);
}

export function useMessageCap(id: string, enabled: boolean) {
  const { api } = useServices();
  return useQuery({
    queryKey: capKeys.message(id),
    queryFn: ({ signal }) => api.messageCap(id, signal),
    enabled,
  });
}

export function useBeachCap(id: string, enabled: boolean) {
  const { api } = useServices();
  return useQuery({
    queryKey: capKeys.beach(id),
    queryFn: ({ signal }) => api.beachCap(id, signal),
    enabled,
  });
}

/** The public link of a CAP message, as the partners and the receivers read it. */
export function capUrl(identifier: string, origin: string = window.location.origin): string {
  return `${origin}/api/v1/cap/alerts/${enc(identifier)}.xml`;
}

export function feedUrl(origin: string = window.location.origin): string {
  return `${origin}/api/v1/cap/feed.atom`;
}

/** The tone of a message type's pill: a new alert, its update, its lifting. */
export function capTone(type: string | null | undefined): string {
  return type === "Alert" ? "tag--level-ok" : type === "Update" ? "tag--level-warn" : "tag--level-none";
}

/** First problem of the settings form, or null (the server checks again). */
export function checkCapSettings(v: CapSettings): string | null {
  if (!/^[^\s,<>&"']{3,120}$/.test(v.sender.trim())) return "sender";
  if (v.sender_name.ar.trim().length < 2 || v.sender_name.fr.trim().length < 2) return "senderName";
  if (v.weather_authority.ar.trim().length < 2 || v.weather_authority.fr.trim().length < 2) return "authority";
  if (!v.contact.trim()) return "contact";
  if (v.web && !/^https:\/\/\S{3,300}$/.test(v.web.trim())) return "web";
  if (!(v.beach_radius_km >= 0.2 && v.beach_radius_km <= 10)) return "radius";
  if (v.public && (!v.approval_ref?.trim() || !v.approval_date)) return "approval";
  return null;
}
