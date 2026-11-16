/**
 * OS15 (docs/phase-os15/design-os15.md): the rapid building damage cards of a disaster or crisis axis. The team
 * leaders fill them on their phone (green usable, yellow limited use, red unsafe); the room reads them in the axis
 * tab «المباني المتضررة» and on the disasters map only (Yamen 2026-11-16: not the daily interactive map).
 */

export type BuildingColour = "green" | "yellow" | "red";
export const BUILDING_COLOURS: readonly BuildingColour[] = ["red", "yellow", "green"];

export interface BuildingAxis {
  id: string;
  number: string;
  name: string;
  kind: string;
}

export interface BuildingRow {
  id: string;
  number: number;
  address: string;
  use: string;
  sector: string | null;
  colour: BuildingColour;
  habitable: boolean;
  dwellings: number;
  cards: number;
  lat: number;
  lon: number;
  last_at: string;
  warning_id: string | null;
}

export interface BuildingSectorRow {
  name: string;
  estimated: number | null;
  done: number;
  red: number;
  yellow: number;
  green: number;
}

export interface BuildingRange {
  low: number;
  high: number;
}

export interface BuildingEstimate {
  covered: boolean;
  expected_buildings: number;
  seen_buildings: number;
  red: BuildingRange;
  yellow: BuildingRange;
  people_out: BuildingRange;
  sectors_without_estimate: string[];
}

export interface BuildingPriority {
  sector: string;
  rank: number;
  left: number;
  damage_rate: number;
  expected_red: number;
  sensitive: number;
  reason: string;
}

export interface BuildingFlag {
  kind: "near_other" | "lighter_often" | "sensitive_open" | "pinned";
  buildings: number[];
  detail: string;
}

export interface BuildingCounts {
  green: number;
  yellow: number;
  red: number;
}

export interface BuildingsState {
  axis: BuildingAxis;
  opens: boolean;
  counts: BuildingCounts;
  cards: number;
  out_dwellings: number;
  people_out: number;
  shelter_free: number | null;
  shelter_gap: number;
  buildings: BuildingRow[];
  sectors: BuildingSectorRow[];
  sensitive: { number: number; use: string; address: string; colour: BuildingColour }[];
  estimate: BuildingEstimate | null;
  priorities: BuildingPriority[];
  flags: BuildingFlag[];
  brief: string;
  can_manage: boolean;
}

export interface BuildingCard {
  client_id: string;
  team: string | null;
  leader_name: string | null;
  device_at: string;
  received_at: string;
  colour: BuildingColour;
  suggested: BuildingColour;
  because: string[];
  seen: string[];
  reason: string | null;
  habitable: boolean;
  restriction: string | null;
  note: string | null;
  storeys: number;
  dwellings: number;
  accuracy_m: number | null;
  pinned: boolean;
  trapped: boolean;
  spoken: boolean;
  photos: { id: string; url: string | null }[];
}

export interface BuildingFile {
  building: BuildingRow;
  axis: BuildingAxis;
  people: number;
  history: BuildingCard[];
  can_manage: boolean;
}

export interface BuildingCriterion {
  key: string;
  ar: string;
  fr: string;
  en: string;
  tone: "red" | "yellow" | "info";
}

export interface BuildingGrid {
  kind: string;
  criteria: BuildingCriterion[];
  gps_max_accuracy_m: number;
  same_building_m: number;
  people_per_dwelling: number;
  max_photos: number;
  sim: boolean;
}

export interface BuildingMapPoint {
  id: string;
  number: number;
  lat: number;
  lon: number;
  colour: BuildingColour;
  use: string;
  address: string;
}

export interface BuildingsMapAxis {
  axis: BuildingAxis;
  counts: BuildingCounts;
  people_out: number;
  shelter_gap: number;
  points: BuildingMapPoint[];
}

/** A point of the coloured layer of the crisis maps (axis map, disasters map). */
export interface BuildingPoint {
  id: string;
  axisId: string;
  number: number;
  lat: number;
  lon: number;
  colour: BuildingColour;
}

export function buildingPoints(axisId: string, rows: readonly { id: string; number: number; lat: number; lon: number; colour: BuildingColour }[]): BuildingPoint[] {
  return rows.map((b) => ({ id: b.id, axisId, number: b.number, lat: b.lat, lon: b.lon, colour: b.colour }));
}

/** «B-007»: the number painted on the placard. */
export function buildingNo(n: number): string {
  return `B-${String(n).padStart(3, "0")}`;
}

/** The criterion's label in the reader's language (the grid carries the three). */
export function criterionLabel(grid: BuildingGrid | undefined, key: string, lang: string): string {
  const c = grid?.criteria.find((x) => x.key === key);
  if (!c) return key;
  return lang.startsWith("ar") ? c.ar : lang.startsWith("fr") ? c.fr : c.en;
}
