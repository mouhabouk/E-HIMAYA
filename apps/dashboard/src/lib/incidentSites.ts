/**
 * IL1 (docs/phase-il/design-il.md): the actual incident locations and the general count of the interventions, under
 * `/api/v1/staff/analytics/sites`. The place of an intervention is the phone's fix of the first vehicle that pressed
 * «وصلت لمكان الحادث» (the report position, marked approximate, when the fix is weak); interventions of one kind inside
 * the merge radius are one place with a repeat counter.
 */
import type { ApiClient } from "./api";
import type { Download } from "./layersApi";

export interface SiteKindNames {
  ar: string;
  fr: string;
  en: string;
}

export interface SiteKind {
  key: string;
  names: SiteKindNames;
  colour: string;
  /** A report category, or «*» for every intervention no other kind takes. */
  category: string;
  classification: string | null;
  radius_m: number | null;
  suggest_aw: boolean;
  shown: boolean;
}

export interface SiteRules {
  radius_m: number;
  accuracy_max_m: number;
  repeat: number;
  repeat_months: number;
}

export interface SitesSettings extends SiteRules {
  kinds: SiteKind[];
}

export interface SitePlace {
  key: string;
  kind: string;
  lat: number;
  lon: number;
  count: number;
  approximate: boolean;
  recurring: boolean;
  first: string;
  last: string;
  units: string[];
  gouvernorat_code: number | null;
  /** A recurring place of a kind proposed to the dangerous addresses, not marked there yet. */
  suggest: boolean;
  aw_marker_id: string | null;
}

export interface SiteEvent {
  incident_id: string;
  at: string;
  title: string | null;
  unit: string | null;
  vehicle: string | null;
  accuracy_m: number | null;
  approximate: boolean;
  lat: number;
  lon: number;
}

export interface SitePlaceCard extends SitePlace {
  events: SiteEvent[];
}

export interface SitesBoard {
  from: string;
  to: string;
  rules: SiteRules;
  kinds: SiteKind[];
  totals: { interventions: number; places: number; recurring: number; approximate: number };
  by_kind: { kind: string; interventions: number; places: number; recurring: number }[];
  places: SitePlace[];
}

export interface CountSeries {
  counts: number[];
  per_30_days: number[];
  change_pct: (number | null)[];
}

export interface CountRow extends CountSeries {
  share_pct: (number | null)[];
}

export interface SitesCompare {
  periods: { from: string; to: string; days: number; total: number }[];
  total: CountSeries;
  kinds: (CountRow & { kind: string })[];
  gouvernorats: (CountRow & { gouvernorat_code: number; name_ar: string | null })[];
  kind_defs: SiteKind[];
}

export interface SitesFilter {
  from: string;
  to: string;
  gouvernorat: number | null;
  kinds: string[];
  unit: string | null;
}

export interface Period {
  from: string;
  to: string;
}

export const SITES_SETTING = "incident.sites";
/** The catch-all kind of the settings. */
export const ANY_CATEGORY = "*";
export const MAX_PERIODS = 3;

const S = "/api/v1/staff/analytics/sites";
const enc = encodeURIComponent;
const XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";

function query(f: SitesFilter) {
  return { from: f.from, to: f.to, gouvernorat: f.gouvernorat, kind: f.kinds, unit: f.unit };
}

function periodsQuery(periods: Period[]): string[] {
  return periods.map((p) => `${p.from}..${p.to}`);
}

export const sitesKeys = {
  board: (f: SitesFilter) => ["incident-sites", "board", f] as const,
  place: (key: string, f: SitesFilter) => ["incident-sites", "place", key, f] as const,
  compare: (periods: Period[], gouvernorat: number | null, kinds: string[]) =>
    ["incident-sites", "compare", periods, gouvernorat, kinds] as const,
};

export function incidentSitesApi(api: ApiClient) {
  return {
    sitesBoard: (f: SitesFilter, signal?: AbortSignal) => api.request<SitesBoard>(S, { query: query(f), signal }),
    sitesPlace: (key: string, f: SitesFilter, signal?: AbortSignal) =>
      api.request<SitePlaceCard>(`${S}/places/${enc(key)}`, {
        query: { from: f.from, to: f.to, gouvernorat: f.gouvernorat, unit: f.unit },
        signal,
      }),
    sitesSuggest: (key: string, address: string, f: SitesFilter) =>
      api.request<{ marker_id: string; status: string }>(`${S}/suggest`, {
        method: "POST",
        body: { key, address, from: f.from, to: f.to, gouvernorat: f.gouvernorat },
      }),
    sitesExport: async (f: SitesFilter, format: "pdf" | "xlsx", recurring: boolean): Promise<Download> => {
      const response = await api.requestRaw(`${S}/export`, {
        query: { ...query(f), format, recurring },
        accept: format === "pdf" ? "application/pdf" : XLSX,
      });
      return { blob: await response.blob(), filename: `incident-sites-${f.from}-${f.to}.${format}` };
    },
    sitesCompare: (periods: Period[], gouvernorat: number | null, kinds: string[], signal?: AbortSignal) =>
      api.request<SitesCompare>(`${S}/compare`, {
        query: { period: periodsQuery(periods), gouvernorat, kind: kinds },
        signal,
      }),
    sitesCompareExport: async (
      periods: Period[],
      gouvernorat: number | null,
      kinds: string[],
      format: "pdf" | "xlsx",
    ): Promise<Download> => {
      const response = await api.requestRaw(`${S}/compare/export`, {
        query: { period: periodsQuery(periods), gouvernorat, kind: kinds, format },
        accept: format === "pdf" ? "application/pdf" : XLSX,
      });
      return { blob: await response.blob(), filename: `incident-count-compare.${format}` };
    },
  };
}

/** The kind's name in the reader's language. */
export function kindName(kind: SiteKind | undefined, lang: string): string {
  if (!kind) return "";
  return lang === "fr" ? kind.names.fr : lang === "en" ? kind.names.en : kind.names.ar;
}

function iso(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

export const PERIOD_PRESETS = ["day", "week", "month", "season", "year"] as const;
export type PeriodPreset = (typeof PERIOD_PRESETS)[number];

/** The period of a preset, ending today (the season: the three months of the current meteorological season). */
export function presetPeriod(preset: PeriodPreset, today: Date = new Date()): Period {
  const to = iso(today);
  const back = (days: number) => iso(new Date(today.getFullYear(), today.getMonth(), today.getDate() - days));
  switch (preset) {
    case "day":
      return { from: to, to };
    case "week":
      return { from: back(6), to };
    case "month":
      return { from: back(29), to };
    case "year":
      return { from: back(364), to };
    case "season": {
      // Winter Dec-Feb, spring Mar-May, summer Jun-Aug, autumn Sep-Nov.
      const m = today.getMonth();
      const startMonth = m - ((m + 1) % 3);
      return { from: iso(new Date(today.getFullYear(), startMonth, 1)), to };
    }
  }
}

/** The filters of the board in the address (`?from=&to=&gouvernorat=&kind=a,b&unit=`), the last month by default. */
export function parseSitesFilter(params: URLSearchParams, national: boolean): SitesFilter {
  const fallback = presetPeriod("month");
  const date = (v: string | null) => (v && /^\d{4}-\d{2}-\d{2}$/.test(v) ? v : null);
  const gov = Number(params.get("gouvernorat"));
  return {
    from: date(params.get("from")) ?? fallback.from,
    to: date(params.get("to")) ?? fallback.to,
    gouvernorat: national && Number.isInteger(gov) && gov >= 1 && gov <= 99 ? gov : null,
    kinds: (params.get("kind") ?? "").split(",").filter((k) => /^[a-z][a-z0-9_]{1,23}$/.test(k)),
    unit: params.get("unit") || null,
  };
}

export function sitesSearch(f: SitesFilter): URLSearchParams {
  const p = new URLSearchParams({ from: f.from, to: f.to });
  if (f.gouvernorat !== null) p.set("gouvernorat", String(f.gouvernorat));
  if (f.kinds.length > 0) p.set("kind", f.kinds.join(","));
  if (f.unit) p.set("unit", f.unit);
  return p;
}

/** The periods of the comparison in the address (`?p=2024-05-01..2025-05-03&p=...`), two years by default. */
export function parsePeriods(params: URLSearchParams, today: Date = new Date()): Period[] {
  const out = params
    .getAll("p")
    .flatMap((raw) => {
      const [from = "", to = ""] = raw.split("..");
      const ok = /^\d{4}-\d{2}-\d{2}$/;
      return ok.test(from) && ok.test(to) && from <= to ? [{ from, to }] : [];
    })
    .slice(0, MAX_PERIODS);
  if (out.length > 0) return out;
  const year = today.getFullYear();
  return [
    { from: `${year - 1}-01-01`, to: `${year - 1}-12-31` },
    { from: `${year}-01-01`, to: iso(today) },
  ];
}

/** Settings read from the stored value, completed with the defaults the server applies. */
export function sitesSettingsOf(value: unknown): SitesSettings {
  const v = (value ?? {}) as Partial<SitesSettings>;
  return {
    radius_m: v.radius_m ?? 50,
    accuracy_max_m: v.accuracy_max_m ?? 30,
    repeat: v.repeat ?? 3,
    repeat_months: v.repeat_months ?? 12,
    kinds: Array.isArray(v.kinds) ? v.kinds : [],
  };
}

/** The first problem of the administrator's settings, or null (the server's own rules, said before sending). */
export function checkSitesSettings(s: SitesSettings): string | null {
  const within = (n: number, min: number, max: number) => Number.isInteger(n) && n >= min && n <= max;
  if (!within(s.radius_m, 10, 1000) || !within(s.accuracy_max_m, 5, 500)) return "range";
  if (!within(s.repeat, 2, 50) || !within(s.repeat_months, 1, 60)) return "range";
  if (s.kinds.length === 0 || s.kinds.length > 40) return "kinds";
  const keys = new Set<string>();
  const rules = new Set<string>();
  for (const k of s.kinds) {
    if (!/^[a-z][a-z0-9_]{1,23}$/.test(k.key)) return "key";
    if ([k.names.ar, k.names.fr, k.names.en].some((n) => n.trim().length < 2 || n.trim().length > 60)) return "name";
    if (!/^#[0-9A-Fa-f]{6}$/.test(k.colour)) return "colour";
    if (k.radius_m !== null && !within(k.radius_m, 10, 2000)) return "range";
    if (keys.has(k.key)) return "duplicateKey";
    keys.add(k.key);
    const rule = `${k.category}/${k.classification ?? ""}`;
    if (rules.has(rule)) return "duplicateRule";
    rules.add(rule);
  }
  return null;
}
