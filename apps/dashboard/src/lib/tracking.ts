/**
 * OS11 (Yamen 2026-11-17/19, additions/31-traccar): the link with the Office's Traccar server
 * (`/api/v1/staff/tracking`): the tab «أجهزة التتبع» of the fleet and the vehicle card opened from the map.
 * The system administrator holds the link (pull by default, or push with a shared secret shown once); the maintenance
 * department links the devices of its gouvernorat to their vehicles.
 */
import type { ApiClient } from "./api";
import { fetchExport, type ExportFormat } from "./exports";
import type { Download } from "./layersApi";

const T = "/api/v1/staff/tracking";

export type TransferMode = "pull" | "push";
export const TRANSFER_MODES: readonly TransferMode[] = ["pull", "push"];
export type LocationSource = "tracker" | "phone";

export interface TrackingLink {
  base_url: string | null;
  token_set: boolean;
  enabled: boolean;
  mode: TransferMode;
  push_secret_set: boolean;
  last_push_at: string | null;
  poll_s: number;
  silence_s: number;
  divergence_m: number;
  down_after_s: number;
  stale_days: number;
  server_version: string | null;
  last_ok_at: string | null;
  last_error: string | null;
  last_error_at: string | null;
  last_fix_at: string | null;
  down_since: string | null;
  devices_synced_at: string | null;
  updated_by_name: string | null;
  updated_at: string;
  devices: number;
  linked: number;
  unmatched: number;
}

export interface TrackingLinkBody {
  base_url?: string;
  /** Left out: the stored token stays; it is never read back. */
  token?: string;
  enabled?: boolean;
  mode?: TransferMode;
  poll_s?: number;
  silence_s?: number;
  divergence_m?: number;
  down_after_s?: number;
  stale_days?: number;
}

export interface LinkTest {
  ok: boolean;
  error: string | null;
  version: string | null;
  devices: number | null;
  groups: number | null;
}

export interface PushSecret {
  secret: string;
  forward_url: string;
  header: string;
}

export interface TrackingDevice {
  traccar_id: number;
  unique_id: string;
  name: string;
  model: string | null;
  category: string | null;
  group_id: number | null;
  group_name: string | null;
  traccar_state: string | null;
  last_update: string | null;
  disabled: boolean;
  ignored: boolean;
  gouvernorat_code: number | null;
  resource_id: string | null;
  resource_label: string | null;
  resource_code: string | null;
  unit_name: string | null;
  matched_by: "auto" | "admin" | null;
  fix_at: string | null;
  stale: boolean;
}

export interface DeviceBody {
  resource_id?: string;
  ignored?: boolean;
  unlink?: boolean;
}

export interface TrackingGroup {
  traccar_id: number;
  name: string;
  gouvernorat_code: number | null;
  set_by: "auto" | "admin";
  devices: number;
}

export interface Hospital {
  name: string;
  road_m: number;
  road_s: number;
  [key: string]: unknown;
}

export interface VehicleCard {
  id: string;
  label: string;
  code: string | null;
  kind: string;
  status: string;
  year: number | null;
  plate: string | null;
  unit_name: string;
  gouvernorat_code: number;
  location: { lat: number; lon: number } | null;
  location_at: string | null;
  location_source: LocationSource | null;
  positioning: "gps" | "phone" | "none";
  odometer_km: number | null;
  device: { name: string; model: string | null } | null;
  tracker: {
    at: string;
    age_s: number;
    kmh: number;
    course: number | null;
    motion: boolean | null;
    ignition: boolean | null;
    odometer_km: number | null;
    odometer_source: "can" | "device" | "traccar" | null;
    power_v: number | null;
    sat: number | null;
    hdop: number | null;
    silent: boolean;
    stale: boolean;
  } | null;
  mission: {
    assignment_id: string;
    incident_id: string;
    status: string;
    incident: { lat: number; lon: number } | null;
    to_incident: { road_m: number; road_s: number; engine: string } | null;
    hospitals: Hospital[];
    total_s: number | null;
    odo_start_km: number | null;
    odo_end_km: number | null;
  } | null;
  divergence_m: number | null;
  /** OS11 package B: the odometer corrected or not, and the oil left before the change (null: no plan or stopped). */
  upkeep?: { corrected: boolean; oil_state: string; oil_left_km: number | null; plan_km: number } | null;
}

export const trackingKeys = {
  all: ["tracking"] as const,
  link: ["tracking", "link"] as const,
  devices: ["tracking", "devices"] as const,
  groups: ["tracking", "groups"] as const,
  card: (id: string) => ["tracking", "card", id] as const,
};

export function trackingApi(api: ApiClient) {
  return {
    trackingLink: (signal?: AbortSignal) => api.request<TrackingLink>(`${T}/link`, { signal }),
    saveTrackingLink: (body: TrackingLinkBody) => api.request<TrackingLink>(`${T}/link`, { method: "PUT", body }),
    testTrackingLink: (body: { base_url?: string; token?: string } = {}) =>
      api.request<LinkTest>(`${T}/link/test`, { method: "POST", body }),
    newPushSecret: () => api.request<PushSecret>(`${T}/link/push-secret`, { method: "POST" }),
    syncTrackingDevices: () => api.request<TrackingLink>(`${T}/sync`, { method: "POST" }),
    trackingDevices: (signal?: AbortSignal) => api.request<TrackingDevice[]>(`${T}/devices`, { signal }),
    patchTrackingDevice: (id: number, body: DeviceBody) =>
      api.request<TrackingDevice>(`${T}/devices/${id}`, { method: "PATCH", body }),
    trackingGroups: (signal?: AbortSignal) => api.request<TrackingGroup[]>(`${T}/groups`, { signal }),
    patchTrackingGroup: (id: number, gouvernorat_code: number | null) =>
      api.request<TrackingGroup>(`${T}/groups/${id}`, { method: "PATCH", body: { gouvernorat_code } }),
    /** The devices tab in Excel, CSV or PDF (the export rule of the platform). */
    exportTrackingDevices: (format: ExportFormat): Promise<Download> =>
      fetchExport(api, `${T}/devices/export`, format, "tracking-devices"),
    vehicleCard: (id: string, signal?: AbortSignal) =>
      api.request<VehicleCard>(`${T}/vehicles/${encodeURIComponent(id)}`, { signal }),
  };
}

/** A duration in whole minutes (at least one), for the road times of the card. */
export function minutes(seconds: number): number {
  return Math.max(1, Math.round(seconds / 60));
}

/** Road distance in kilometres with one decimal. */
export function km(metres: number): number {
  return Math.round(metres / 100) / 10;
}
