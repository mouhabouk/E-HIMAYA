import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import type { MapPoi, MapPolygon } from "../components/MapView";
import { useServices } from "../context/services";
import type { ApiClient } from "./api";
import { useLanguage } from "./hooks";
import type { Language } from "../i18n";

/**
 * OS13: the daily fire readiness level of the forest zones (docs/phase-os13/design-os13.md). Each forest zone (a
 * délégation with 5 km² of forest or more) gets a level from 1 to 5 by comparing its noon FWI with its own history
 * in the same month; the room accepts, edits or refuses the proposal of its gouvernorat. The page is a tab of the
 * weather suggestions (/weather/suggestions/readiness); the map draws the zones as an optional layer of /map, and
 * the decision window shows the day's levels. The system administrator hides or reveals the whole idea (feature
 * «fire_readiness» of the permissions page).
 */

export const READINESS_LEVELS = [1, 2, 3, 4, 5] as const;
export type ReadinessLevel = (typeof READINESS_LEVELS)[number];
export const ACTION_KEYS = ["towers", "patrols", "teams", "burning", "shift", "citizens", "neighbours"] as const;
export type ActionKey = (typeof ACTION_KEYS)[number];
export type Decision = "accept" | "edit" | "refuse";
export type ProposalStatus = "pending" | "accepted" | "edited" | "refused";
export type Texts = Record<Language, string>;
export type ActionTable = Record<string, Record<ActionKey, Texts>>;

/** The colour of each level (green → dark red), never shown without its number and name. */
export const LEVEL_COLOURS: Readonly<Record<ReadinessLevel, string>> = {
  1: "#188038",
  2: "#e0a800",
  3: "#f08c00",
  4: "#d7141a",
  5: "#6b0f1a",
};

export interface ReadinessZone {
  delegation_id: number;
  name: Texts;
  forest_km2: number;
  /** Today, tomorrow, the day after (null: no forecast yet). */
  levels: (number | null)[];
  fwi: (number | null)[];
  /** «Higher than N % of the days of this month» (null without history). */
  rank: (number | null)[];
  why: (string | null)[];
  percentiles: Record<string, number> | null;
  history_simulated: boolean;
  /** OS23: the 3-month SPI of the zone, and whether the drought raised each day by one level. */
  spi3?: number | null;
  drought?: boolean[] | null;
  decided: number | null;
}

export interface EarlierProposal {
  id: string;
  computed_at: string;
  levels: number[];
  status: ProposalStatus;
  reason: string | null;
  decided_by_name: string | null;
  decided_at: string | null;
  superseded_at: string | null;
}

export interface ReadinessProposal {
  id: string;
  gouvernorat_code: number;
  day: string;
  computed_at: string;
  levels: number[];
  status: ProposalStatus;
  zones: ReadinessZone[];
  decided_levels: Record<string, number> | null;
  reason: string | null;
  decided_by_name: string | null;
  decided_at: string | null;
  reminded_at: string | null;
  schedule_items: number;
  simulated: boolean;
  can_decide: boolean;
  axis_suggested: boolean;
  earlier: EarlierProposal[];
}

export interface ReadinessOverview {
  day: string;
  in_season: boolean;
  actions: ActionTable;
  actions_simulated: boolean;
  compute_after: string;
  remind_at: string;
  proposals: ReadinessProposal[];
  climate_points: number;
  climate_simulated: boolean;
}

export interface DecideBody {
  decision: Decision;
  reason?: string;
  levels?: Record<string, number>;
}

export interface DecideResult {
  proposal: ReadinessProposal;
  schedule: "added" | "locked" | "none" | "skipped";
  schedule_items: number;
  /** Report 20 (ط2): the activities of tomorrow's forecast level put in tomorrow's programme, as a draft. */
  tomorrow_items?: number;
  cancelled_items: number;
}

export interface ZoneFeature {
  type: "Feature";
  id: number;
  geometry: { type: "Polygon" | "MultiPolygon"; coordinates: unknown };
  properties: {
    delegation_id: number;
    gouvernorat_code: number;
    name: Texts;
    forest_km2: number;
    level: number;
    computed: number;
    fwi: number | null;
    rank: number | null;
    why: string | null;
    status: ProposalStatus | null;
    proposal_id: string | null;
    label: [number | null, number | null];
  };
}

export interface ZonesLayer {
  type: "FeatureCollection";
  day: string;
  features: ZoneFeature[];
  simulated: boolean;
}

export interface ZoneDetail {
  delegation_id: number;
  gouvernorat_code: number;
  forest_km2: number;
  forest_areas: number;
  zone: Omit<ReadinessZone, "decided"> | null;
  history: { day: string; level: number | null; fwi: number | null; decided: number | null; status: ProposalStatus }[];
}

/** The national setting «fire.readiness». */
export interface ReadinessSettings {
  season_start_month: number;
  season_end_month: number;
  compute_after: string;
  remind_at: string;
  actions_simulated: boolean;
  actions: ActionTable;
}

const B = "/api/v1/staff/fire-readiness";

export function fireReadinessApi(api: ApiClient) {
  return {
    fireReadiness: (signal?: AbortSignal, day?: string) =>
      api.request<ReadinessOverview>(B, { query: day ? { day } : {}, signal }),
    fireReadinessZones: (offset: number, signal?: AbortSignal) =>
      api.request<ZonesLayer>(`${B}/zones`, { query: { offset }, signal }),
    fireReadinessZone: (delegationId: number, signal?: AbortSignal) =>
      api.request<ZoneDetail>(`${B}/zones/${delegationId}`, { signal }),
    decideFireReadiness: (proposalId: string, body: DecideBody) =>
      api.request<DecideResult>(`${B}/${encodeURIComponent(proposalId)}/decide`, { method: "POST", body }),
  };
}

export const readinessKeys = {
  all: ["fire-readiness"] as const,
  overview: ["fire-readiness", "overview"] as const,
  zones: (offset: number) => ["fire-readiness", "zones", offset] as const,
  zone: (id: number) => ["fire-readiness", "zone", id] as const,
};

/** The level in force of a zone today: the decided one, else the computed one. */
export function levelOf(zone: ReadinessZone, day = 0): number | null {
  return day === 0 && zone.decided !== null ? zone.decided : (zone.levels[day] ?? null);
}

export function isLevel(n: unknown): n is ReadinessLevel {
  return typeof n === "number" && READINESS_LEVELS.includes(n as ReadinessLevel);
}

/** Outer rings of a GeoJSON Polygon or MultiPolygon. */
function polygonsOf(g: ZoneFeature["geometry"]): [number, number][][][] {
  if (g.type === "Polygon") return [g.coordinates as [number, number][][]];
  return g.coordinates as [number, number][][][];
}

/** The forest zones of one day as polygons coloured by level, and a marker at each zone's centre. */
export function zoneShapes(
  layer: ZonesLayer | undefined,
  name: (z: ZoneFeature["properties"]) => string,
  subtitle: (z: ZoneFeature["properties"]) => string,
): { polygons: MapPolygon[]; pois: MapPoi[] } {
  const polygons: MapPolygon[] = [];
  const pois: MapPoi[] = [];
  for (const f of layer?.features ?? []) {
    const p = f.properties;
    const colour = isLevel(p.level) ? LEVEL_COLOURS[p.level] : LEVEL_COLOURS[1];
    polygonsOf(f.geometry).forEach((rings, n) =>
      polygons.push({
        id: `readiness-${p.delegation_id}-${n}`,
        coordinates: rings,
        tone: p.level >= 4 ? "high" : p.level >= 3 ? "medium" : "low",
        colour,
        outline: "solid",
      }),
    );
    const [lon, lat] = p.label;
    if (lon !== null && lat !== null) {
      pois.push({
        id: `readiness-${p.delegation_id}`,
        lon,
        lat,
        kind: "place",
        title: name(p),
        subtitle: subtitle(p),
        colour,
        href: `/weather/suggestions/readiness?zone=${p.delegation_id}`,
      });
    }
  }
  return { polygons, pois };
}

/** The optional layer «مستوى التأهب للحرائق» of the interactive map (/map): one day's levels of the forest zones. */
export function useReadinessLayer(
  enabled: boolean,
  offset: number,
): { pois: MapPoi[]; polygons: MapPolygon[]; count: number; simulated: boolean; isError: boolean } {
  const { api } = useServices();
  const { t } = useTranslation();
  const lang = useLanguage();
  const q = useQuery({
    queryKey: readinessKeys.zones(offset),
    enabled,
    queryFn: ({ signal }) => api.fireReadinessZones(offset, signal),
    refetchInterval: 10 * 60_000,
  });
  return useMemo(() => {
    const data = enabled ? q.data : undefined;
    const shapes = zoneShapes(
      data,
      (p) => p.name[lang] || p.name.ar,
      (p) =>
        [
          t("fireReadiness.levelN", { n: p.level, name: t(`fireReadiness.level.${p.level}`) }),
          p.fwi !== null ? `FWI ${p.fwi}` : null,
          p.status ? t(`fireReadiness.status.${p.status}`) : null,
        ]
          .filter(Boolean)
          .join(" · "),
    );
    return { ...shapes, count: data?.features.length ?? 0, simulated: data?.simulated ?? false, isError: q.isError };
    // t changes with the language only.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [enabled, q.data, q.isError, lang]);
}
