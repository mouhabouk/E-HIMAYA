import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import type { MapPoi, MapPolygon } from "../components/MapView";
import { useServices } from "../context/services";
import type { ApiClient } from "./api";
import { useLanguage } from "./hooks";
import type { Language } from "../i18n";

/**
 * OS23: the extra forecasting sources (docs/phase-os23/design-os23.md). GloFAS, the river discharge forecast of the
 * Copernicus Emergency Management Service, at the river points (an optional layer of /map, the tab «تصريف الأودية»
 * of the weather suggestions, a window per point, a line of the flood advisory and a kind of alert suggestion); the
 * SPI drought index from the rain archive (an optional layer of /map, and an input of the fire readiness level). The
 * system administrator hides or reveals the whole idea (feature «forecast_sources» of the permissions page).
 */

export type Texts = Record<Language, string>;
export type RiverLevel = "minimal" | "low" | "moderate" | "high";
export const RIVER_LEVELS: readonly RiverLevel[] = ["high", "moderate", "low", "minimal"];
/** Never shown without the level's word. */
export const RIVER_COLOURS: Readonly<Record<RiverLevel, string>> = {
  minimal: "#188038",
  low: "#e0a800",
  moderate: "#f08c00",
  high: "#d7141a",
};
export const RETURN_PERIODS = [2, 5, 20] as const;
export const RP_COLOURS: Readonly<Record<string, string>> = {
  "2": "#b88a00",
  "5": "#c25e00",
  "20": "#d7141a",
};

export type SpiClass =
  | "extreme_dry"
  | "severe_dry"
  | "moderate_dry"
  | "normal"
  | "moderate_wet"
  | "severe_wet"
  | "extreme_wet";
export const SPI_CLASSES: readonly SpiClass[] = [
  "extreme_dry",
  "severe_dry",
  "moderate_dry",
  "normal",
  "moderate_wet",
  "severe_wet",
  "extreme_wet",
];
export const SPI_COLOURS: Readonly<Record<SpiClass, string>> = {
  extreme_dry: "#7a1f00",
  severe_dry: "#c25e00",
  moderate_dry: "#f08c00",
  normal: "#e3e7ef",
  moderate_wet: "#7fb2e5",
  severe_wet: "#2f6fc0",
  extreme_wet: "#123f8c",
};
export const SPI_SCALES = [1, 3, 6, 12] as const;

export interface Outlook {
  level: RiverLevel;
  day: string | null;
  probability: number;
  return_period: number | null;
  issued_on: string;
  fetched_at: string;
  source: string;
  simulated: boolean;
}

export interface RiverPoint {
  id: number;
  key: string;
  name: Texts;
  river: Texts;
  lat: number;
  lon: number;
  gouvernorat_code: number | null;
  enabled: boolean;
  thresholds: Record<string, number> | null;
  thresholds_source: string | null;
  thresholds_years: number | null;
  outlook: Outlook | null;
  medians: number[];
  archived_at?: string | null;
  archived_by_name?: string | null;
}

export interface RiverIn {
  key: string;
  name: Texts;
  river: Texts;
  lat: number;
  lon: number;
}

export interface RiversOut {
  items: RiverPoint[];
  attribution: string;
  simulated: boolean;
  probability: number;
  horizon_days: number;
}

export interface RiverDay {
  day: string;
  min: number;
  p25: number;
  median: number;
  p75: number;
  max: number;
  exceed: Record<string, number>;
}

export interface RiverDetail extends RiverPoint {
  days: RiverDay[];
  members: number | null;
}

export interface SpiCell {
  point_id: number;
  lat: number;
  lon: number;
  value: number;
  spi_class: SpiClass;
  rain_mm: number;
  normal_mm: number | null;
}

export interface SpiOut {
  scale: number;
  year: number | null;
  month: number | null;
  step_deg: number;
  first_year: number | null;
  last_year: number | null;
  cells: SpiCell[];
  simulated: boolean;
  points_total: number;
}

/** The keys the system administrator enters: the Copernicus EWDS token and the Open-Meteo key (commercial plan). */
export type KeySource = "ewds" | "open_meteo";
export const KEY_SOURCES: readonly KeySource[] = ["open_meteo", "ewds"];

export interface KeyOut {
  has_key: boolean;
  key_hint: string | null;
  last_test_ok: boolean | null;
  last_test_at: string | null;
  last_test_detail: string | null;
}

export interface SourcesSettings {
  glofas_enabled: boolean;
  glofas_method: "open_meteo" | "ewds";
  probability: number;
  horizon_days: number;
  river_distance_km: number;
  alert_from: "moderate" | "high";
  spi_enabled: boolean;
  spi_scales: number[];
  reference_years: number;
  fire_raise_at: number;
  fire_from_level: number;
  flood_note: boolean;
}

/** The river line of a flood advisory (inputs.river) and the drought note (inputs.drought). */
export interface FloodRiver {
  point_id: number;
  key: string;
  name: Texts;
  river: Texts;
  distance_km: number;
  level: RiverLevel;
  day: string | null;
  probability: number;
  return_period: number | null;
  issued_on: string;
  simulated: boolean;
}
export interface FloodDrought {
  spi3: number;
  class: SpiClass;
  simulated: boolean;
}

const B = "/api/v1/staff/forecast-sources";

export function forecastSourcesApi(api: ApiClient) {
  return {
    rivers: (signal?: AbortSignal) => api.request<RiversOut>(`${B}/rivers`, { signal }),
    river: (id: number, signal?: AbortSignal) => api.request<RiverDetail>(`${B}/rivers/${id}`, { signal }),
    setRiverEnabled: (id: number, enabled: boolean) =>
      api.request<RiverPoint>(`${B}/rivers/${id}`, {
        method: "PATCH",
        body: { enabled },
      }),
    addRiver: (body: RiverIn) => api.request<RiverPoint>(`${B}/rivers`, { method: "POST", body }),
    archiveRiver: (id: number) => api.request<RiverPoint>(`${B}/rivers/${id}/archive`, { method: "POST" }),
    spi: (scale: number, signal?: AbortSignal) => api.request<SpiOut>(`${B}/spi`, { query: { scale }, signal }),
    sourceKey: (source: KeySource, signal?: AbortSignal) => api.request<KeyOut>(`${B}/key/${source}`, { signal }),
    saveSourceKey: (source: KeySource, apiKey: string) =>
      api.request<KeyOut>(`${B}/key/${source}`, { method: "PUT", body: { api_key: apiKey } }),
    testSourceKey: (source: KeySource) => api.request<KeyOut>(`${B}/key/${source}/test`, { method: "POST" }),
  };
}

export const sourcesKeys = {
  all: ["forecast-sources"] as const,
  rivers: ["forecast-sources", "rivers"] as const,
  river: (id: number) => ["forecast-sources", "river", id] as const,
  spi: (scale: number) => ["forecast-sources", "spi", scale] as const,
  key: (source: KeySource) => ["forecast-sources", "key", source] as const,
};

export const RIVERS_PATH = "/weather/suggestions/rivers";
export const SPI_PATH = "/weather/suggestions/rivers/spi";

export function isRiverLevel(v: unknown): v is RiverLevel {
  return typeof v === "string" && (RIVER_LEVELS as readonly string[]).includes(v);
}

/** The square of a grid cell around its point, as a closed ring of [lon, lat]. */
export function cellRing(lat: number, lon: number, step: number): [number, number][] {
  const h = step / 2;
  return [
    [lon - h, lat - h],
    [lon + h, lat - h],
    [lon + h, lat + h],
    [lon - h, lat + h],
    [lon - h, lat - h],
  ];
}

/** The optional layer «تصريف الأودية المتوقّع (GloFAS)» of /map: a marker per river point, coloured by its level. */
export function useRiverLayer(enabled: boolean): {
  pois: MapPoi[];
  count: number;
  alerts: number;
  simulated: boolean;
} {
  const { api } = useServices();
  const { t } = useTranslation();
  const lang = useLanguage();
  const q = useQuery({
    queryKey: sourcesKeys.rivers,
    enabled,
    queryFn: ({ signal }) => api.rivers(signal),
    refetchInterval: 15 * 60_000,
  });
  return useMemo(() => {
    const data = enabled ? q.data : undefined;
    const pois: MapPoi[] = (data?.items ?? [])
      .filter((p) => p.enabled)
      .map((p) => {
        const level: RiverLevel = p.outlook?.level ?? "minimal";
        return {
          id: `glofas-${p.id}`,
          lon: p.lon,
          lat: p.lat,
          kind: "place",
          title: `${p.river[lang] || p.river.ar} · ${p.name[lang] || p.name.ar}`,
          subtitle: p.outlook
            ? [
                t(`forecastSources.level.${level}`),
                p.outlook.return_period
                  ? t("forecastSources.exceeds", {
                      rp: p.outlook.return_period,
                      pct: Math.round(p.outlook.probability * 100),
                    })
                  : null,
                p.outlook.simulated ? "[SIM]" : null,
              ]
                .filter(Boolean)
                .join(" · ")
            : t("forecastSources.noForecast"),
          colour: RIVER_COLOURS[level],
          href: `${RIVERS_PATH}?point=${p.id}`,
        };
      });
    const alerts = (data?.items ?? []).filter((p) => p.outlook && p.outlook.level !== "minimal").length;
    return {
      pois,
      count: pois.length,
      alerts,
      simulated: data?.simulated ?? false,
    };
    // t changes with the language only.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [enabled, q.data, lang]);
}

/** The optional layer «مؤشر الجفاف SPI» of /map: the grid cells out of the normal class, coloured by class. */
export function useSpiLayer(
  enabled: boolean,
  scale: number,
): {
  polygons: MapPolygon[];
  count: number;
  simulated: boolean;
  month: string | null;
} {
  const { api } = useServices();
  const q = useQuery({
    queryKey: sourcesKeys.spi(scale),
    enabled,
    queryFn: ({ signal }) => api.spi(scale, signal),
    refetchInterval: 60 * 60_000,
  });
  return useMemo(() => {
    const data = enabled ? q.data : undefined;
    const polygons: MapPolygon[] = (data?.cells ?? [])
      .filter((c) => c.spi_class !== "normal")
      .map((c) => ({
        id: `spi-${c.point_id}`,
        coordinates: [cellRing(c.lat, c.lon, data?.step_deg ?? 0.25)],
        tone: c.value <= -1.5 ? "high" : c.value <= -1 ? "medium" : "low",
        colour: SPI_COLOURS[c.spi_class],
        outline: "solid",
      }));
    const month = data?.year && data.month ? `${String(data.month).padStart(2, "0")}/${data.year}` : null;
    return {
      polygons,
      count: polygons.length,
      simulated: data?.simulated ?? false,
      month,
    };
  }, [enabled, q.data]);
}
