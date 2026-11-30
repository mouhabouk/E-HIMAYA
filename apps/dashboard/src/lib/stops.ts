/**
 * Stops outside the stations (Yamen 2026-11-30, additions/gasoil-app): the stops of the tracked vehicles far from any
 * unit or excluded site (`/api/v1/staff/tracking/stops`), set against the interventions recorded for them, reviewed by
 * the room, and shown for verification only: a stop is never counted as an intervention. The optional «stops» layer of
 * the interactive map draws those still to verify and the excluded sites; its source stays the tab.
 */
import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import type { MapPoi } from "../components/MapView";
import { useServices } from "../context/services";
import type { ApiClient, QueryValue } from "./api";
import { fetchExport, type ExportFormat } from "./exports";
import type { Download } from "./layersApi";

const T = "/api/v1/staff/tracking";

export type StopClass = "probable" | "long";
export type StopState = "open" | "recorded" | "intervention" | "not_intervention";
export const STOP_STATES: readonly StopState[] = ["open", "recorded", "intervention", "not_intervention"];
export const STOP_STATE_TONE: Record<StopState, string> = {
  open: "amber",
  recorded: "green",
  intervention: "sky",
  not_intervention: "slate",
};
export type StopReason = "refuel" | "workshop" | "meal" | "admin" | "training" | "traffic" | "other";
export const STOP_REASONS: readonly StopReason[] = ["refuel", "workshop", "meal", "admin", "training", "traffic", "other"];
export type SiteKind = "workshop" | "lodging" | "advanced_post" | "fuel_station" | "admin" | "other";
export const SITE_KINDS: readonly SiteKind[] = ["workshop", "lodging", "advanced_post", "fuel_station", "admin", "other"];

export interface StopsPeriod {
  start?: string;
  end?: string;
  gouvernorat?: number | null;
}

export interface Stop {
  id: string;
  resource_id: string;
  code: string | null;
  label: string;
  kind: string;
  unit_name: string;
  gouvernorat_code: number;
  started_at: string;
  ended_at: string;
  minutes: number;
  lat: number;
  lon: number;
  site_m: number | null;
  klass: StopClass;
  state: StopState;
  incident_id: string | null;
  nearby_incident_id: string | null;
  incident_category: string | null;
  incident_opened_at: string | null;
  reason: StopReason | null;
  note: string | null;
  reviewed_by_name: string | null;
  reviewed_at: string | null;
}

export interface StopSummaryRow {
  id: string;
  code: string | null;
  label: string;
  kind: string;
  unit_name: string;
  gouvernorat_code: number;
  stops: number;
  hours: number;
  open: number;
  recorded: number;
  reviewed: number;
  interventions: number;
  ratio: number | null;
  tone: "green" | "amber" | "red";
}

export interface StopSummary {
  rows: StopSummaryRow[];
  tracked: number;
  vehicles: number;
  stops: number;
  hours: number;
  open: number;
  interventions: number;
  ratio: number | null;
  median_minutes: number | null;
  sites: number;
}

/** One month of a vehicle or of the scope: probable interventions from the tracker against those recorded. */
export interface StopMonthCell {
  stops: number;
  hours: number;
  avg_minutes: number | null;
  long: number;
  long_hours: number;
  interventions: number;
  gap: number;
  ratio: number | null;
}

export interface StopMonthRow extends StopMonthCell {
  id: string;
  code: string | null;
  label: string;
  kind: string;
  unit_name: string;
  month: string;
}

export interface StopMonthly {
  months: string[];
  rows: StopMonthRow[];
  totals: (StopMonthCell & { month: string })[];
}

/** A place where the vehicles keep stopping without an intervention, offered as an excluded site. */
export interface StopHotspot {
  lat: number;
  lon: number;
  stops: number;
  vehicles: number;
  hours: number;
  open: number;
  first_at: string;
  last_at: string;
  gouvernorat_code: number;
  reason: StopReason | null;
  radius_m: number;
}

export interface StopFilters {
  klass?: StopClass | null;
  min_minutes?: number | null;
}

export interface StopSite {
  id: string;
  gouvernorat_code: number;
  name: string;
  kind: SiteKind;
  lat: number;
  lon: number;
  radius_m: number | null;
  note: string | null;
  state: "active" | "archived";
  created_by_name: string | null;
  updated_by_name: string | null;
  updated_at: string;
}

export interface SiteBody {
  name?: string;
  kind?: SiteKind;
  lat?: number;
  lon?: number;
  radius_m?: number | null;
  note?: string | null;
  gouvernorat_code?: number | null;
}

export interface StopSettings {
  stop_min_minutes: number;
  stop_radius_m: number;
  stop_site_m: number;
  stop_long_hours: number;
  stop_alert_minutes: number;
  stops_scanned_on: string | null;
  updated_by_name: string | null;
}

export type StopSettingsBody = Partial<Omit<StopSettings, "stops_scanned_on" | "updated_by_name">>;

export interface ReviewBody {
  outcome: "intervention" | "not_intervention";
  incident_id?: string | null;
  reason?: StopReason | null;
  note?: string | null;
}

export interface StopCandidate {
  id: string;
  category: string;
  status: string;
  opened_at: string;
  distance_m: number;
}

export interface ScanOut {
  removed: number;
  vehicles: number;
  found: number;
  kept: number;
  errors: number;
}

function q(p: { [key: string]: QueryValue }): Record<string, QueryValue> {
  const out: Record<string, QueryValue> = {};
  for (const [k, v] of Object.entries(p)) if (v !== undefined && v !== null && v !== "") out[k] = v;
  return out;
}

/** Every query starts with ["tracking"], so the sync kinds «stops» and «upkeep» reload them with the fleet's tabs. */
export const stopKeys = {
  list: (p: StopsPeriod, state: StopState | null, f: StopFilters = {}) => ["tracking", "stops", p, state, f] as const,
  summary: (p: StopsPeriod) => ["tracking", "stops-summary", p] as const,
  monthly: (p: StopsPeriod) => ["tracking", "stops-monthly", p] as const,
  hotspots: (p: StopsPeriod) => ["tracking", "stops-hotspots", p] as const,
  sites: (g: number | null) => ["tracking", "stop-sites", g] as const,
  settings: ["tracking", "stop-settings"] as const,
  layer: ["tracking", "stops-layer"] as const,
  candidates: (id: string) => ["tracking", "stop-candidates", id] as const,
};

export function stopsApi(api: ApiClient) {
  return {
    stops: (p: StopsPeriod, state: StopState | null, signal?: AbortSignal, f: StopFilters = {}) =>
      api.request<Stop[]>(`${T}/stops`, { query: q({ ...p, state, ...f }), signal }),
    exportStops: (p: StopsPeriod, state: StopState | null, format: ExportFormat, f: StopFilters = {}): Promise<Download> =>
      fetchExport(api, `${T}/stops/export`, format, "stops", { query: q({ ...p, state, ...f }) }),
    stopMonthly: (p: StopsPeriod, signal?: AbortSignal) => api.request<StopMonthly>(`${T}/stops/monthly`, { query: q({ ...p }), signal }),
    exportStopMonthly: (p: StopsPeriod, format: ExportFormat): Promise<Download> =>
      fetchExport(api, `${T}/stops/monthly/export`, format, "stops-monthly", { query: q({ ...p }) }),
    stopHotspots: (p: StopsPeriod, signal?: AbortSignal) => api.request<StopHotspot[]>(`${T}/stops/hotspots`, { query: q({ ...p }), signal }),
    exportStopHotspots: (p: StopsPeriod, format: ExportFormat): Promise<Download> =>
      fetchExport(api, `${T}/stops/hotspots/export`, format, "stop-hotspots", { query: q({ ...p }) }),
    stopSummary: (p: StopsPeriod, signal?: AbortSignal) => api.request<StopSummary>(`${T}/stops/summary`, { query: q({ ...p }), signal }),
    exportStopSummary: (p: StopsPeriod, format: ExportFormat): Promise<Download> =>
      fetchExport(api, `${T}/stops/summary/export`, format, "stops-summary", { query: q({ ...p }) }),
    stopCandidates: (id: string, signal?: AbortSignal) =>
      api.request<StopCandidate[]>(`${T}/stops/${encodeURIComponent(id)}/candidates`, { signal }),
    reviewStop: (id: string, body: ReviewBody) =>
      api.request<Stop>(`${T}/stops/${encodeURIComponent(id)}/review`, { method: "POST", body }),
    scanStops: (body: { start: string; end: string; gouvernorat?: number | null }) =>
      api.request<ScanOut>(`${T}/stops/scan`, { method: "POST", body }),
    stopSettings: (signal?: AbortSignal) => api.request<StopSettings>(`${T}/stops/settings`, { signal }),
    saveStopSettings: (body: StopSettingsBody) => api.request<StopSettings>(`${T}/stops/settings`, { method: "PUT", body }),
    stopSites: (gouvernorat: number | null, signal?: AbortSignal) =>
      api.request<StopSite[]>(`${T}/stop-sites`, { query: q({ gouvernorat }), signal }),
    exportStopSites: (gouvernorat: number | null, format: ExportFormat): Promise<Download> =>
      fetchExport(api, `${T}/stop-sites/export`, format, "stop-sites", { query: q({ gouvernorat }) }),
    addStopSite: (body: SiteBody) => api.request<StopSite>(`${T}/stop-sites`, { method: "POST", body }),
    editStopSite: (id: string, body: SiteBody) =>
      api.request<StopSite>(`${T}/stop-sites/${encodeURIComponent(id)}`, { method: "PATCH", body }),
    archiveStopSite: (id: string) => api.request<StopSite>(`${T}/stop-sites/${encodeURIComponent(id)}/archive`, { method: "POST" }),
    stopLayer: (signal?: AbortSignal) => api.request<{ stops: Stop[]; sites: StopSite[] }>(`${T}/stops/layer`, { signal }),
  };
}

// Mockup 42-gasoil/05: orange a probable intervention, violet a long stop to check, blue a station or excluded site.
export const STOP_COLOUR: Record<StopClass | "site", string> = { probable: "#E07B00", long: "#7838A0", site: "#1E3A8A" };
const PIN = "M12 2a7 7 0 0 0-7 7c0 5 7 13 7 13s7-8 7-13a7 7 0 0 0-7-7zm0 9.5A2.5 2.5 0 1 1 12 6.5a2.5 2.5 0 0 1 0 5z";
const SQUARE = "M5 5h14v14H5z";

/**
 * The «stops» layer of the interactive map: the stops of the last week still to verify, coloured by their class, and the
 * excluded sites. A point opens the tab on its vehicle; nothing is ever drawn as an intervention.
 */
export function useStopsLayer(enabled: boolean): { pois: MapPoi[]; isError: boolean } {
  const { api } = useServices();
  const { t, i18n } = useTranslation();
  const query = useQuery({ queryKey: stopKeys.layer, enabled, refetchInterval: 600_000, queryFn: ({ signal }) => api.stopLayer(signal) });
  return useMemo(() => {
    const data = enabled && query.data ? query.data : { stops: [], sites: [] };
    const time = new Intl.DateTimeFormat(i18n.language, { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
    const pois: MapPoi[] = data.stops.map((s) => ({
      id: `stop-${s.id}`,
      lat: s.lat,
      lon: s.lon,
      kind: "place",
      title: [s.code, s.label].filter(Boolean).join(" · "),
      subtitle: t("stops.layerSubtitle", { minutes: s.minutes, klass: t(`stops.klass.${s.klass}`) }),
      href: `/fleet/tracking/stops?vehicle=${encodeURIComponent(s.resource_id)}`,
      iconPath: PIN,
      colour: STOP_COLOUR[s.klass],
      details: [
        `${time.format(new Date(s.started_at))} → ${time.format(new Date(s.ended_at))}`,
        s.nearby_incident_id ? t("stops.nearby") : t("stops.noneHere"),
        t("stops.forCheck"),
      ],
    }));
    for (const site of data.sites) {
      pois.push({
        id: `stop-site-${site.id}`,
        lat: site.lat,
        lon: site.lon,
        kind: "place",
        title: site.name,
        subtitle: t(`stops.siteKind.${site.kind}`),
        iconPath: SQUARE,
        colour: STOP_COLOUR.site,
        details: [t("stops.siteExcluded")],
      });
    }
    return { pois, isError: query.isError };
  }, [enabled, query.data, query.isError, t, i18n.language]);
}
