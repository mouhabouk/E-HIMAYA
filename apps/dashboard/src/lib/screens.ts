/**
 * OS17 (docs/phase-os17/design-os17.md): the large screen of a centre or of the operations room. The dashboard pairs
 * it and sets it (`/api/v1/staff/screens`, tab «شاشات العرض» of the fleet); the television reads its board with a
 * token of its own (`/api/v1/screen`), without an agent's sign-in.
 */
import type { ApiClient } from "./api";
import { ApiError, buildUrl, errorCodeFrom } from "./api";
import type { Basemap } from "./basemap";
import type { VehicleState } from "./inventory";
import type { LifeStep } from "./life";

export type ScreenPage = "board" | "map";
export type ScreenLang = "ar" | "fr" | "en";
export type TickerTheme = "navy" | "red" | "green" | "purple" | "teal" | "amber" | "night" | "light";
export type ScreenContent = "centre" | "gouvernorat" | "national";
/** A kind's key: a built-in one (alert, handover, leader_instruction, director_instruction, news, info, pinned) or one
 * a manager added («k_…»). The kinds are a national list read from the server. */
export type ItemKind = string;
export type KindPlace = "pinned" | "ticker";
export type KindTone = "red" | "navy" | "purple" | "green" | "amber" | "teal" | "sky" | "orange" | "slate";
export const KIND_TONES: readonly KindTone[] = ["red", "navy", "purple", "green", "amber", "teal", "sky", "orange", "slate"];
/** The icons a kind may carry (the server's list). */
export const KIND_ICONS = [
  "warning",
  "campaign",
  "policy",
  "description",
  "schedule",
  "keep",
  "groups",
  "calendarMonth",
  "localFireDepartment",
  "medicalServices",
  "healthAndSafety",
  "water",
  "map",
  "localShipping",
  "crisisAlert",
] as const;
export type KindIcon = (typeof KIND_ICONS)[number];

export interface ItemKindDef {
  key: ItemKind;
  name: { ar: string; fr?: string; en?: string };
  place: KindPlace;
  tone: KindTone;
  icon: KindIcon;
  sort: number;
  active: boolean;
  builtin: boolean;
  /** The central room's axis: its lines lead the bar and cross the board on a band. */
  urgent: boolean;
  /** None: a national axis; else the gouvernorat whose manager added it (only that gouvernorat sees it). */
  gouvernorat_code: number | null;
  /** «إخفاء عندنا»: a built-in axis this room hid for itself (the other rooms keep it). */
  hidden?: boolean;
  updated_by_name: string | null;
  version: number;
}

export interface KindBody {
  name: { ar: string; fr?: string; en?: string };
  place: KindPlace;
  tone: KindTone;
  icon: KindIcon;
  urgent?: boolean;
}

export interface ScreenSettings {
  pages: ScreenPage[];
  seconds: number;
  dispatch: boolean;
  sound: boolean;
  night: "auto" | "always" | "never";
  names: "full" | "initials" | "hidden";
  lang: ScreenLang;
  ticker_theme: TickerTheme;
  ticker_speed: "slow" | "normal" | "fast";
  ticker_size: "small" | "medium" | "large";
  programme: boolean;
}

export const DEFAULT_SETTINGS: ScreenSettings = {
  pages: ["board", "map"],
  seconds: 20,
  dispatch: true,
  sound: true,
  night: "auto",
  names: "initials",
  lang: "ar",
  ticker_theme: "navy",
  ticker_speed: "normal",
  ticker_size: "medium",
  programme: true,
};

/** Text on background, the same pairs as the server (screens/domain.py), each at 4.5:1 or more. */
export const TICKER_THEMES: Record<TickerTheme, { text: string; background: string }> = {
  navy: { text: "#FFFFFF", background: "#1F3FA0" },
  red: { text: "#FFFFFF", background: "#D7141A" },
  green: { text: "#FFFFFF", background: "#188038" },
  purple: { text: "#FFFFFF", background: "#7838A0" },
  teal: { text: "#FFFFFF", background: "#00806A" },
  amber: { text: "#182038", background: "#F5B400" },
  night: { text: "#FFFFFF", background: "#182038" },
  light: { text: "#182038", background: "#FFFFFF" },
};
export const TICKER_THEME_KEYS = Object.keys(TICKER_THEMES) as TickerTheme[];

export interface Named {
  ar: string;
  fr: string;
  en?: string;
}

export interface BoardVehicle {
  id: string;
  label: string;
  code: string | null;
  kind: string;
  category: string | null;
  category_name: Record<string, string> | null;
  state: VehicleState;
  step: "ordered" | "en_route" | "on_scene" | "left_scene" | "at_hospital" | null;
  since: string | null;
  incident_id: string | null;
  leader: string | null;
  crew: number | null;
  unit: Named | null;
  host: Named | null;
  guest: boolean;
  out_reason: string | null;
  position: { lat: number; lon: number } | null;
}

export interface BoardIncident {
  id: string;
  category: string;
  classification: string | null;
  severity: number | null;
  level: string | null;
  opened_at: string;
  delegation: Named | null;
  vehicles: { label: string; step: BoardVehicle["step"] }[];
  position: { lat: number; lon: number } | null;
  /** OS25: the report's line, absent while the administrator stops it on the screens. */
  life?: LifeStep[];
}

export interface BoardDispatch {
  id: string;
  incident_id: string;
  at: string;
  category: string;
  classification: string | null;
  delegation: Named | null;
  vehicles: string[];
}

export interface BoardWeather {
  time: string;
  temperature_c: number | null;
  wind_speed_kmh: number | null;
  wind_gust_kmh: number | null;
  wind_direction_deg: number | null;
  relative_humidity_pct: number | null;
  fire_danger: { class: string; fwi: number } | null;
  weather_code: number | null;
  readiness_level: number | null;
  simulated: boolean;
}

export interface BoardLine {
  id: string;
  kind: ItemKind;
  text: string;
  severity?: string | null;
  /** The kind's name in the screen's language, its tone and icon. */
  label: string;
  tone: KindTone;
  icon: KindIcon;
  urgent?: boolean;
  /** Written by the central room. */
  central?: boolean;
}

/** The central room's screen: one row per gouvernorat. */
export interface BoardRegion {
  code: number;
  name: Named;
  states: Partial<Record<VehicleState, number>>;
  incidents: number;
}

export interface Board {
  screen: { id: string; name: string; content: ScreenContent; settings: ScreenSettings };
  now: string;
  centre: { id: string; name: Named; lat: number | null; lon: number | null } | null;
  gouvernorat: { code: number | null; name: Named | null };
  states: Partial<Record<VehicleState, number>>;
  vehicles: BoardVehicle[];
  incidents: BoardIncident[];
  dispatch: BoardDispatch[];
  duty: { availability: Record<string, number>; teams: number; crew: number };
  programme: { id: string; activity: string; title: string; starts_at: string | null; ends_at: string | null; place: string | null }[];
  weather: BoardWeather | null;
  /** The satellite and hybrid sources of the map page (the same as every map of the platform). */
  basemap: Basemap | null;
  pinned: { id: string; kind: ItemKind; text: string; since: string; label?: string; tone?: KindTone; icon?: KindIcon }[];
  ticker: BoardLine[];
  /** The central room's urgent lines, on a band across the board. */
  directives: BoardLine[];
  regions: BoardRegion[];
  units: { id: string; name: Named; lat: number; lon: number; ours: boolean }[];
}

export interface Screen {
  id: string;
  name: string;
  content: ScreenContent;
  unit: { id: string; name: Named } | null;
  gouvernorat_code: number | null;
  settings: ScreenSettings;
  paired: boolean;
  online: boolean;
  last_seen_at: string | null;
  device_label: string | null;
  paired_by_name: string | null;
  created_at: string;
  version: number;
}

export interface ScreenItem {
  id: string;
  kind: ItemKind;
  text: { ar: string; fr?: string; en?: string };
  gouvernorat_code: number | null;
  /** The central room's line: the gouvernorats it goes to (null: all of them). */
  central: boolean;
  targets: number[] | null;
  unit: { id: string; name: Named } | null;
  starts_at: string;
  ends_at: string | null;
  created_by_name: string | null;
  created_at: string;
  updated_by_name: string | null;
  updated_at: string | null;
  version: number;
}

export interface PairBody {
  code: string;
  name: string;
  content: ScreenContent;
  unit_id?: string | null;
  gouvernorat_code?: number | null;
  settings: ScreenSettings;
}

export interface ItemBody {
  kind: ItemKind;
  text: { ar: string; fr?: string; en?: string };
  unit_id?: string | null;
  gouvernorat_code?: number | null;
  /** The central room: the gouvernorats a line goes to, or all of them. */
  targets?: number[] | null;
  everywhere?: boolean;
  ends_at?: string | null;
}

const S = "/api/v1/staff/screens";
const enc = encodeURIComponent;

export const screenKeys = {
  list: (gouvernorat: number | null) => ["screens", gouvernorat] as const,
  items: (gouvernorat: number | null) => ["screens", "items", gouvernorat] as const,
  preview: (id: string) => ["screens", "preview", id] as const,
  kinds: (gouvernorat: number | null) => ["screens", "kinds", gouvernorat] as const,
};

export function screensApi(api: ApiClient) {
  return {
    screens: (gouvernorat: number | null, signal?: AbortSignal) =>
      api.request<Screen[]>(S, { query: { gouvernorat }, signal }),
    pairScreen: (body: PairBody) => api.request<Screen>(S, { method: "POST", body }),
    updateScreen: (id: string, body: { version: number; name?: string; settings?: ScreenSettings }) =>
      api.request<Screen>(`${S}/${enc(id)}`, { method: "PATCH", body }),
    revokeScreen: (id: string) => api.request<undefined>(`${S}/${enc(id)}`, { method: "DELETE" }),
    screenPreview: (id: string, signal?: AbortSignal) => api.request<Board>(`${S}/${enc(id)}/board`, { signal }),
    screenItems: (gouvernorat: number | null, signal?: AbortSignal) =>
      api.request<ScreenItem[]>(`${S}/items`, { query: { gouvernorat }, signal }),
    addScreenItem: (body: ItemBody) => api.request<ScreenItem>(`${S}/items`, { method: "POST", body }),
    updateScreenItem: (id: string, body: { version: number; kind?: ItemKind; text?: ItemBody["text"]; ends_at?: string | null; targets?: number[]; everywhere?: boolean }) =>
      api.request<ScreenItem>(`${S}/items/${enc(id)}`, { method: "PATCH", body }),
    screenKinds: (gouvernorat: number | null, signal?: AbortSignal) =>
      api.request<ItemKindDef[]>(`${S}/kinds`, { query: { gouvernorat }, signal }),
    addScreenKind: (body: KindBody) => api.request<ItemKindDef>(`${S}/kinds`, { method: "POST", body }),
    updateScreenKind: (key: string, body: Partial<KindBody> & { version: number; active?: boolean; sort?: number }) =>
      api.request<ItemKindDef>(`${S}/kinds/${enc(key)}`, { method: "PATCH", body }),
    hideScreenKind: (key: string) => api.request<undefined>(`${S}/kinds/${enc(key)}/hide`, { method: "POST" }),
    showScreenKind: (key: string) => api.request<undefined>(`${S}/kinds/${enc(key)}/hide`, { method: "DELETE" }),
    removeScreenKind: (key: string) => api.request<undefined>(`${S}/kinds/${enc(key)}`, { method: "DELETE" }),
    withdrawScreenItem: (id: string) => api.request<undefined>(`${S}/items/${enc(id)}`, { method: "DELETE" }),
  };
}

// ---------------------------------------------------------------- the television (no sign-in)

export interface Pairing {
  id: string;
  code: string;
  secret: string;
  expires_at: string;
}

export type PairingState = { status: "waiting" | "expired" } | { status: "paired"; token: string; name: string };

/** The television's own client: plain requests with its pairing secret or its device token, never a person's. */
export function deviceClient(baseUrl: string, fetchImpl: typeof fetch = (...a) => globalThis.fetch(...a)) {
  async function call<T>(path: string, init: { method?: string; headers?: Record<string, string>; signal?: AbortSignal } = {}): Promise<T> {
    let response: Response;
    try {
      response = await fetchImpl(buildUrl(baseUrl, path), { ...init, headers: { Accept: "application/json", ...init.headers } });
    } catch (e) {
      if (e instanceof DOMException && e.name === "AbortError") throw e;
      throw new ApiError(0, "network_error", null);
    }
    if (!response.ok) {
      let detail: unknown;
      try {
        detail = ((await response.json()) as { detail?: unknown }).detail ?? null;
      } catch {
        detail = null;
      }
      throw new ApiError(response.status, errorCodeFrom(response.status, detail), detail);
    }
    return (await response.json()) as T;
  }
  return {
    pair: () => call<Pairing>("/api/v1/screen/pairings", { method: "POST" }),
    pairingState: (p: Pairing, signal?: AbortSignal) =>
      call<PairingState>(`/api/v1/screen/pairings/${enc(p.id)}`, { headers: { "X-Pairing-Secret": p.secret }, signal }),
    board: (token: string, signal?: AbortSignal) =>
      call<Board>("/api/v1/screen/board", { headers: { "X-Screen-Token": token }, signal }),
  };
}

export const TOKEN_KEY = "ehimaya.screen.token";
export const SHOWN_KEY = "ehimaya.screen.dispatched";

export function readStored(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

export function store(key: string, value: string | null): void {
  try {
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, value);
  } catch {
    // A television without storage pairs again after a restart.
  }
}

/** Night colours: always, never, or from 19:00 to 07:00 in Tunisia. */
export function isNight(mode: ScreenSettings["night"], now: Date): boolean {
  if (mode !== "auto") return mode === "always";
  const hour = Number(new Intl.DateTimeFormat("en-GB", { hour: "numeric", hourCycle: "h23", timeZone: "Africa/Tunis" }).format(now));
  return hour >= 19 || hour < 7;
}

/** Seconds a line of the news bar takes to cross the screen, from its length and the chosen speed. */
export function tickerDuration(chars: number, speed: ScreenSettings["ticker_speed"]): number {
  const perChar = { slow: 0.32, normal: 0.22, fast: 0.14 }[speed];
  return Math.max(20, Math.round(chars * perChar + 12));
}

/** The news bar moves so that the start of a line comes in first: from the left in Arabic, from the right otherwise. */
export function tickerDirection(lang: ScreenLang): "ltr-in" | "rtl-in" {
  return lang === "ar" ? "ltr-in" : "rtl-in";
}

export function minutesSince(iso: string | null, now: Date): number | null {
  if (!iso) return null;
  return Math.max(0, Math.floor((now.getTime() - Date.parse(iso)) / 60000));
}

export function named(n: Named | null | undefined, lang: ScreenLang): string {
  if (!n) return "";
  return (lang === "ar" ? n.ar : lang === "en" ? (n.en ?? n.fr) : n.fr) || n.ar;
}
