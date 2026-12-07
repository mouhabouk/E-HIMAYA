import { useQuery } from "@tanstack/react-query";
import type { ApiClient } from "./api";
import { useServices } from "../context/services";
import { useAuth } from "../context/auth";
import type {
  Audience,
  AudienceIn,
  SeesRow,
  WhoOut,
  Announcement,
  Feature,
  FeatureRule,
  FeatureRuleIn,
  FeatureSystem,
  Ideas,
  MyFeatures,
  PreviewRow,
  SystemGrantIn,
  SystemGrantOut,
  SystemMessage,
} from "./featureTypes";

export type * from "./featureTypes";

/**
 * What the system administrator grants and hides (L4, docs/phase-l/design-l4.md §8). The API enforces it on every
 * request; the dashboard follows it so a hidden page or button is not shown and a granted one is.
 */

const F = "/api/v1/staff/features";
const enc = encodeURIComponent;

export function featuresApi(api: ApiClient) {
  return {
    myFeatures: (signal?: AbortSignal) => api.request<MyFeatures>(`${F}/mine`, { signal }),
    featureCatalogue: (signal?: AbortSignal) => api.request<Feature[]>(`${F}/catalogue`, { signal }),
    featureRules: (includeEnded: boolean, signal?: AbortSignal) =>
      api.request<FeatureRule[]>(`${F}/rules`, { signal, query: { include_ended: includeEnded } }),
    createFeatureRule: (body: FeatureRuleIn) => api.request<FeatureRule>(`${F}/rules`, { method: "POST", body }),
    revokeFeatureRule: (id: string, reason: string) =>
      api.request<FeatureRule>(`${F}/rules/${enc(id)}/revoke`, { method: "POST", body: { reason } }),
    featurePreview: (roles: string[], gouvernorat: number | null, subject: string | null, signal?: AbortSignal) =>
      api.request<PreviewRow[]>(`${F}/preview`, { signal, query: { roles, gouvernorat, subject } }),
    // Who sees what (2026-11-17): the groups of agents, and the two questions.
    featureAudiences: (signal?: AbortSignal) => api.request<Audience[]>(`${F}/audiences`, { signal }),
    createAudience: (body: AudienceIn) => api.request<Audience>(`${F}/audiences`, { method: "POST", body }),
    updateAudience: (id: string, body: AudienceIn) =>
      api.request<Audience>(`${F}/audiences/${enc(id)}`, { method: "PUT", body }),
    featureExplain: (key: string, signal?: AbortSignal) => api.request<WhoOut>(`${F}/explain`, { signal, query: { key } }),
    featureSees: (
      who: { account?: string | null; roles?: string[]; gouvernorat?: number | null; subject?: string | null },
      signal?: AbortSignal,
    ) =>
      api.request<SeesRow[]>(`${F}/sees`, {
        signal,
        query: {
          account: who.account ?? null,
          roles: who.roles?.join(",") ?? null,
          gouvernorat: who.gouvernorat ?? null,
          subject: who.subject ?? null,
        },
      }),
    // The axes of the system (2026-11-16).
    featureIdeas: (signal?: AbortSignal) => api.request<Ideas>(`${F}/ideas`, { signal }),
    // The systems of the menu as a whole (2026-11-13).
    featureSystems: (signal?: AbortSignal) => api.request<FeatureSystem[]>(`${F}/systems`, { signal }),
    grantFeatureSystem: (key: string, body: SystemGrantIn) =>
      api.request<SystemGrantOut>(`${F}/systems/${enc(key)}/grant`, { method: "POST", body }),
  };
}

/** The dashboard path of each page and tab of the catalogue (the API's catalogue names the same paths). */
export const PAGE_PATHS: readonly (readonly [string, string])[] = [
  ["/", "home"],
  ["/reports/late", "reports.late"],
  ["/reports/geo-queue", "reports.geo_queue"],
  ["/reports", "reports"],
  ["/incidents", "incidents"],
  ["/address-warnings", "address_warnings"],
  ["/liaison", "liaison"],
  ["/par", "par"],
  ["/room-guide", "room_guide"],
  ["/call-cards", "call_cards"],
  ["/map", "map"],
  ["/streams", "streams"],
  ["/sensors", "sensors"],
  ["/towers", "towers"],
  ["/drones", "drones"],
  ["/calls", "calls"],
  ["/resource-requests", "resource_requests"],
  ["/resources", "resources"],
  ["/inventory", "inventory"],
  ["/vision", "vision"],
  ["/forecast", "forecast"],
  ["/citizens", "citizens"],
  ["/admin", "admin_board"],
  ["/coverage", "coverage"],
  ["/fleet/maintenance", "fleet.maintenance"],
  ["/fleet/archive", "fleet.archive"],
  ["/fleet/log", "fleet.log"],
  ["/fleet/consumables", "consumables"],
  ["/fleet/screens", "fleet.screens"],
  ["/fleet/tracking/vehicles", "tracking.card"],
  ["/fleet/tracking/odometer", "tracking.odometer"],
  ["/fleet/tracking/oil", "tracking.oil"],
  ["/fleet/tracking/vouchers", "tracking.vouchers"],
  ["/fleet/tracking/fuel", "tracking.fuel"],
  ["/fleet/tracking/costs", "tracking.costs"],
  ["/fleet/tracking/stops", "tracking.stops"],
  ["/fleet/tracking", "tracking"],
  ["/fleet", "fleet"],
  ["/crew/agents", "field_agents"],
  ["/crew", "crew"],
  ["/schedule/exchange", "schedule_exchange"],
  ["/schedule", "schedule"],
  ["/command", "command"],
  ["/axes", "axes"],
  ["/plans", "plans"],
  ["/register/dispatches", "dispatches"],
  ["/register", "register"],
  ["/committee", "committee"],
  ["/programmes/securings/closed", "securings.closed"],
  ["/programmes/securings", "securings"],
  ["/programmes", "programmes"],
  ["/coastal", "coastal"],
  ["/notifications", "notifications"],
  ["/weather/suggestions/readiness", "fire_readiness"],
  ["/weather/suggestions/rivers/spi", "forecast_sources.spi"],
  ["/weather/suggestions/rivers", "forecast_sources"],
  ["/weather/suggestions", "weather"],
  ["/safety-tips", "safety_tips"],
  ["/emergency-guide", "emergency_guide"],
  ["/contact", "contact"],
  ["/volunteers", "volunteers"],
  ["/inspection-results/upcoming", "inspection_results.upcoming"],
  ["/inspection-results/live", "inspection_results.live"],
  ["/inspection-results", "inspection_results"],
  ["/inspection-admin", "inspection_admin"],
  ["/inspections", "inspections"],
  ["/personnel/training/bank", "training.bank"],
  ["/personnel/training/media", "training.media"],
  ["/personnel/training/campaigns", "training.campaigns"],
  ["/personnel/training/board", "training.board"],
  ["/personnel/training/results", "training.results"],
  ["/personnel/training/suggestions", "training.suggestions"],
  ["/personnel/training/slots", "training.slots"],
  ["/personnel/training/sync", "training.sync"],
  ["/personnel/training", "training"],
  ["/personnel/absences", "personnel.absences"],
  ["/personnel/strength", "personnel.strength"],
  ["/personnel", "personnel"],
  ["/doctors", "doctors"],
  ["/medical-committee", "medical_committee"],
  ["/rewards", "rewards"],
  ["/orgs/certificates/counter", "counter"],
  ["/orgs/certificates", "certificates"],
  ["/orgs/prevention", "prevention"],
  ["/orgs", "orgs"],
  ["/analytics/sites", "analytics.sites"],
  ["/analytics/compare", "analytics.compare"],
  ["/analytics", "analytics"],
  ["/reports-library", "reports_library"],
  ["/report-templates", "report_templates"],
  ["/memory", "memory"],
  ["/library", "library"],
  ["/layers", "layers"],
  ["/settings/ai/models", "ai_models"],
  ["/settings/ai/learning", "ai_learning"],
  ["/settings/ai", "ai_settings"],
  ["/settings/systems", "systems"],
  ["/settings/sync", "data_sync"],
  ["/settings/menu", "menu_order"],
  ["/settings", "settings"],
  ["/references", "references"],
  ["/accounts", "accounts"],
  ["/audit", "audit"],
  ["/system-logs", "system_logs"],
  ["/sql", "sql_console"],
  ["/dev/map", "repo_map"],
  ["/changes", "changes"],
  ["/auditor", "auditor"],
  ["/break-glass", "break_glass"],
  ["/permissions", "permissions"],
  ["/window", "window"],
  ["/drills", "drill"],
  ["/snacr", "snacr"],
  ["/strategies", "strategies"],
];

/** The page (or tab) a dashboard path belongs to: the longest path that contains it. */
export function featureOfPath(pathname: string): string | null {
  for (const [path, key] of PAGE_PATHS) {
    if (path === "/" ? pathname === "/" : pathname === path || pathname.startsWith(`${path}/`)) return key;
  }
  return null;
}

/** The page of a feature key (`schedule.approve` → `schedule`). */
export const pageOf = (key: string): string => key.split(".")[0] ?? key;

export interface FeatureAccess {
  granted: ReadonlySet<string>;
  hidden: ReadonlySet<string>;
  lent: Readonly<Record<string, string>>;
  /** The systems the administrator suspended for the caller, with the message to show in their place. */
  suspended?: Readonly<Record<string, SystemMessage>>;
}

const NONE: FeatureAccess = { granted: new Set(), hidden: new Set(), lent: {}, suspended: {} };

/** The caller's grants and hidings; none while loading or on error (the API enforces them anyway). */
export function useMyFeatures(): FeatureAccess {
  const { api } = useServices();
  const { user } = useAuth();
  const q = useQuery({
    queryKey: ["features", "mine", user?.identity.subject ?? ""],
    queryFn: ({ signal }) => api.myFeatures(signal),
    enabled: user !== null,
    staleTime: 60_000,
  });
  if (!q.data) return NONE;
  return {
    granted: new Set(q.data.granted),
    hidden: new Set(q.data.hidden),
    lent: q.data.lent ?? {},
    suspended: q.data.suspended ?? {},
  };
}

/** Phase 5: the system administrator's message for the dashboard (the same answer as the caller's features). */
export function useAnnouncement(): Announcement | null {
  const { api } = useServices();
  const { user } = useAuth();
  const q = useQuery({
    queryKey: ["features", "mine", user?.identity.subject ?? ""],
    queryFn: ({ signal }) => api.myFeatures(signal),
    enabled: user !== null,
    staleTime: 60_000,
  });
  return q.data?.announcement ?? null;
}

/** Minutes without activity before the dashboard signs out (setting `security.staff_idle_minutes`, 20 by default). */
export function useIdleMinutes(): number {
  const { api } = useServices();
  const { user } = useAuth();
  const q = useQuery({
    queryKey: ["features", "mine", user?.identity.subject ?? ""],
    queryFn: ({ signal }) => api.myFeatures(signal),
    enabled: user !== null,
    staleTime: 60_000,
  });
  return q.data?.idle_minutes ?? DEFAULT_IDLE_MINUTES;
}

export const DEFAULT_IDLE_MINUTES = 20;
export const IDLE_MINUTES_RANGE = { min: 2, max: 480 } as const;

/** Open to the caller: held through their roles or granted, and not hidden. */
export function allowed(access: FeatureAccess, key: string | null, byRole: boolean): boolean {
  if (key === null) return byRole;
  if (access.hidden.has(key) || access.hidden.has(pageOf(key))) return false;
  return byRole || access.granted.has(key);
}

/** The roles granted features lend on one page (its own grant and those of its tabs and buttons). */
export function lentRoles(access: FeatureAccess, page: string): string[] {
  return Object.entries(access.lent)
    .filter(([key]) => pageOf(key) === page)
    .map(([, role]) => role);
}

/**
 * The finer elements of a page (Yamen 2026-11-17): the items of a list the administrator withholds from the caller
 * (catalogue keys ``reports.cat_<category>`` and ``orgs.kind_<activity>``). ``keep`` stays listed (a value already
 * saved on a record). The API refuses a hidden item anyway.
 */
export const ITEM_PREFIX = { report_category: "reports.cat_", org_kind: "orgs.kind_" } as const;

export function visibleItems<T extends string>(
  access: FeatureAccess,
  list: keyof typeof ITEM_PREFIX,
  values: readonly T[],
  keep?: T | null,
): T[] {
  const prefix = ITEM_PREFIX[list];
  return values.filter((v) => v === keep || !access.hidden.has(`${prefix}${v}`));
}

export function useVisibleItems<T extends string>(list: keyof typeof ITEM_PREFIX, values: readonly T[], keep?: T | null): T[] {
  return visibleItems(useMyFeatures(), list, values, keep);
}

/** One feature for a button: shown when the roles allow it or it was granted, never when hidden. */
export function useCan(key: string, byRole: boolean): boolean {
  return allowed(useMyFeatures(), key, byRole);
}
