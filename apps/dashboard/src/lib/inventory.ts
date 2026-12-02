import type { FeatureCollection } from "geojson";
import { fetchExport, type ExportFormat } from "./exports";
import type { ApiClient } from "./api";
import type { Download } from "./layersApi";

/**
 * Resources register of every gouvernorat (phase R1, docs/phase-r/design-resources.md §2): the national catalogue,
 * vehicles with their specifications, equipment by quantity, staff with their specialities.
 */

export type CategoryKind = "vehicle" | "equipment" | "skill";
export const FAMILIES = ["vehicles", "equipment", "boats", "air", "ppe"] as const;
export type Family = (typeof FAMILIES)[number];
/** OS3: "assigned" by the interventions; ready, reinforcement, broken by the rooms; maintenance, retired by the
 * maintenance department. */
export const VEHICLE_STATES = ["ready", "assigned", "reinforcement", "broken", "maintenance", "retired"] as const;
export type VehicleState = (typeof VEHICLE_STATES)[number];
export const WRITABLE_STATES = ["ready", "maintenance", "broken"] as const;
export type WritableState = (typeof WRITABLE_STATES)[number];
export const AVAILABILITY = ["on_duty", "rest", "leave", "sick", "training", "mission"] as const;
export type Availability = (typeof AVAILABILITY)[number];
export type Entity = "vehicles" | "stock" | "agents";
export type SpecValue = number | boolean;

/** State colours (design system tones). */
export const STATE_TONE: Readonly<Record<VehicleState, string>> = {
  ready: "green",
  assigned: "sky",
  reinforcement: "purple",
  maintenance: "amber",
  broken: "red",
  retired: "navy",
};

export interface Names {
  ar: string;
  fr: string;
  en: string;
}

export interface SpecDef {
  key: string;
  unit: string;
  type: "number" | "bool";
  name: Names;
}

export interface Category {
  key: string;
  kind: CategoryKind;
  family: Family | null;
  name: Names;
  specs: SpecDef[];
  levels: number;
  position: number;
  active: boolean;
}

export interface Catalogue {
  items: Category[];
  can_manage: boolean;
}

export interface CategoryBody {
  key: string;
  kind: CategoryKind;
  family: Family | null;
  name: Names;
  specs: SpecDef[];
  levels: number;
  position: number;
}

export type CategoryPatch = Partial<Omit<CategoryBody, "key" | "kind">> & { active?: boolean };

export interface UnitRow {
  id: string;
  name_ar: string;
  name_fr: string;
  kind: string;
  gouvernorat_code: number;
  vehicles: number;
  vehicles_ready: number;
  equipment_ready: number;
  equipment_broken: number;
  agents: number;
  agents_on_duty: number;
  verified_at: string | null;
  verified_by_name: string | null;
  stale: boolean;
  can_edit: boolean;
}

export interface Tally {
  ready: number;
  assigned: number;
  reinforcement?: number;
  maintenance: number;
  broken: number;
  retired?: number;
}

export interface GouvernoratRow {
  code: number;
  name_ar: string;
  name_fr: string;
  name_en: string;
  units: number;
  stale_units: number;
  vehicles: Tally;
  equipment: Tally;
  agents: number;
  agents_on_duty: number;
}

export interface CategoryTotal extends Tally {
  key: string;
  kind: CategoryKind;
}

export interface SkillTotal {
  key: string;
  agents: number;
  ready: number;
  expired: number;
}

export interface Overview {
  gouvernorats: GouvernoratRow[];
  categories: CategoryTotal[];
  skills: SkillTotal[];
  can_list: boolean;
  can_edit: boolean;
  can_see_names: boolean;
}

/** OS11 (Yamen 2026-11-19): a vehicle is placed by its GPS tracker, by the staff app when connected, or not at all. */
export const POSITIONINGS = ["gps", "phone", "none"] as const;
export type Positioning = (typeof POSITIONINGS)[number];

export interface Vehicle {
  id: string;
  unit_id: string;
  unit_name: string;
  gouvernorat_code: number;
  category_key: string | null;
  kind: string;
  label: string;
  code: string | null;
  specs: Record<string, SpecValue>;
  state: VehicleState;
  year: number | null;
  notes: string | null;
  /** OS3: the card of the maintenance department. */
  plate?: string | null;
  odometer_km?: number | null;
  acquired_on?: string | null;
  /** OS11: how the vehicle is placed (its Traccar device, the staff app, or none: off the map). */
  positioning?: Positioning;
  /** Its own fuel when it differs from its type's (null: its type's, else gasoil). */
  fuel_type?: string | null;
  stationed_unit_id?: string | null;
  stationed_unit_name?: string | null;
  stationed_gouvernorat_code?: number | null;
  stationed_since?: string | null;
  fault?: string | null;
  workshop?: string | null;
  maint_reason?: string | null;
  maint_since?: string | null;
  maint_until?: string | null;
  retired_on?: string | null;
  retire_decision?: string | null;
  retire_reason?: string | null;
  version: number;
  updated_at: string;
}

export interface VehicleBody {
  unit_id: string;
  category_key: string;
  label: string;
  code: string | null;
  specs: Record<string, SpecValue>;
  state: WritableState;
  year: number | null;
  notes: string | null;
  plate?: string | null;
  odometer_km?: number | null;
  acquired_on?: string | null;
  positioning?: Positioning;
  /** Left out: unchanged; null: its type's fuel. */
  fuel_type?: string | null;
  reason: string;
  version?: number;
}

export interface StockLine {
  id: string;
  unit_id: string;
  unit_name: string;
  gouvernorat_code: number;
  category_key: string;
  specs: Record<string, SpecValue>;
  qty_ready: number;
  qty_broken: number;
  notes: string | null;
  /** Carried by this vehicle of the unit (R3); null: kept at the unit. */
  vehicle_id?: string | null;
  vehicle_label?: string | null;
  version: number;
  updated_at: string;
}

export interface StockBody {
  unit_id: string;
  category_key: string;
  specs: Record<string, SpecValue>;
  qty_ready: number;
  qty_broken: number;
  notes: string | null;
  vehicle_id?: string | null;
  reason: string;
  version?: number;
}

export interface Skill {
  skill_key: string;
  level: number;
  cert_expires: string | null;
}

export interface AgentSkill extends Skill {
  expired: boolean;
}

export interface Agent {
  id: string;
  unit_id: string;
  unit_name: string;
  gouvernorat_code: number;
  /** Personal data: null outside the operations rooms. */
  matricule: string | null;
  full_name: string | null;
  phone: string | null;
  rank: string | null;
  availability: Availability;
  skills: AgentSkill[];
  notes: string | null;
  version: number;
  updated_at: string;
}

export interface AgentBody {
  unit_id: string;
  matricule: string;
  full_name: string;
  rank: string | null;
  phone: string | null;
  availability: Availability;
  skills: Skill[];
  notes: string | null;
  reason: string;
  version?: number;
}

export interface Listing<T> {
  items: T[];
  can_edit: boolean;
  /** Vehicles (OS3): the rooms set the state, the maintenance department the workshop. */
  can_set_state?: boolean;
  can_maintain?: boolean;
}

export interface AgentListing extends Listing<Agent> {
  can_see_names: boolean;
  can_export_names: boolean;
}

export interface InventoryRevision {
  id: string;
  entity: "vehicle" | "stock" | "agent";
  entity_id: string;
  action: "create" | "update" | "delete" | "import" | "transfer_out" | "transfer_in";
  snapshot: Record<string, unknown>;
  reason: string | null;
  created_by_name: string | null;
  created_at: string;
}

export interface ImportProblem {
  code: string;
  entity: string;
  line?: number | null;
  value?: string | null;
}

export interface ImportCounts {
  new: number;
  changed: number;
  unchanged: number;
}

export interface InventoryImport {
  format: "xlsx" | "csv" | "json";
  gouvernorat_code: number;
  applied: boolean;
  vehicles: ImportCounts;
  stock: ImportCounts;
  agents: ImportCounts;
  errors: ImportProblem[];
  warnings: ImportProblem[];
  // R4b: the file's columns by sheet, those no field matched, and the register's fields.
  headings: Partial<Record<Entity, string[]>>;
  unknown: Partial<Record<Entity, string[]>>;
  fields: Partial<Record<Entity, string[]>>;
}

/** R4b: per sheet, a column of the file to a field of the register. */
export type ColumnMapping = Partial<Record<Entity, Record<string, string>>>;

export interface ImportProfile {
  id: string;
  name: string;
  gouvernorat_code: number | null;
  mapping: ColumnMapping;
  created_by_name: string | null;
  created_at: string;
  can_delete: boolean;
}

export interface ImportProfileBody {
  name: string;
  mapping: ColumnMapping;
  shared: boolean;
}

export interface ImportOptions {
  mapping?: ColumnMapping;
  profile?: string | null;
}

// ---------------------------------------------------------------- transfers between gouvernorats (R3)

export type TransferStatus = "pending" | "accepted" | "refused" | "cancelled";

export interface Transfer {
  id: string;
  agent_id: string;
  matricule: string | null;
  full_name: string | null;
  rank: string | null;
  skills: string[];
  from_gouvernorat: number;
  from_unit_name: string;
  to_gouvernorat: number;
  to_unit_name: string | null;
  effective_on: string | null;
  status: TransferStatus;
  reason: string;
  decision_reason: string | null;
  requested_by_name: string | null;
  requested_at: string;
  decided_by_name: string | null;
  decided_at: string | null;
  can_decide: boolean;
  can_cancel: boolean;
}

export interface TransferBody {
  to_gouvernorat: number;
  effective_on: string | null;
  reason: string;
}

export interface ListQuery {
  gouvernorat: number | null;
  unit: string | null;
  category: string | null;
}

// ---------------------------------------------------------------- search (phase R2)

export type SpecCondition = [number | null, number | null] | boolean;

/** One question across the gouvernorats the caller sees ("fire trucks of 2000 L or more", "divers"). */
export interface SearchQuery {
  what: Entity;
  category: string | null;
  specs: Record<string, SpecCondition>;
  ready_only: boolean;
  min_level: number | null;
  valid_cert: boolean;
  gouvernorats: number[] | null;
  /** RS1: only inside the area of this crisis axis, widened by ``margin_km``. */
  axis_id?: string | null;
  margin_km?: number;
}

export const EMPTY_SEARCH: SearchQuery = {
  what: "vehicles",
  category: null,
  specs: {},
  ready_only: false,
  min_level: null,
  valid_cert: false,
  gouvernorats: null,
};

export interface SearchUnit {
  id: string;
  name_ar: string;
  name_fr: string;
  lat: number | null;
  lon: number | null;
  total: number;
  ready: number;
}

export interface SearchGouvernorat {
  code: number;
  name_ar: string;
  name_fr: string;
  name_en: string;
  lat: number | null;
  lon: number | null;
  total: number;
  ready: number;
  units: SearchUnit[];
}

/** The axis a search was confined to (RS1); ``by_area`` false: no drawn area, its gouvernorats were searched. */
export interface SearchAxis {
  id: string;
  number: string;
  by_area: boolean;
  margin_km: number;
}

/** Counts only, by gouvernorat and unit: no name, whoever asks. */
export interface SearchResult {
  what: Entity;
  total: number;
  ready: number;
  gouvernorats: SearchGouvernorat[];
  axis?: SearchAxis | null;
}

/** The search carried to the map in the address (`/map?resources=…`). */
export function searchParam(q: SearchQuery): string {
  return JSON.stringify(q);
}

function isCondition(v: unknown): v is SpecCondition {
  return (
    typeof v === "boolean" ||
    (Array.isArray(v) && v.length === 2 && v.every((x) => x === null || typeof x === "number"))
  );
}

/** The search read back from the address; null when it is missing or not a search. */
export function parseSearch(raw: string | null): SearchQuery | null {
  if (!raw) return null;
  try {
    const v = JSON.parse(raw) as Partial<Record<keyof SearchQuery, unknown>>;
    if (v.what !== "vehicles" && v.what !== "stock" && v.what !== "agents") return null;
    const specs = typeof v.specs === "object" && v.specs !== null ? Object.entries(v.specs) : [];
    return {
      what: v.what,
      category: typeof v.category === "string" ? v.category : null,
      specs: Object.fromEntries(specs.filter((e): e is [string, SpecCondition] => isCondition(e[1]))),
      ready_only: v.ready_only === true,
      min_level: typeof v.min_level === "number" ? v.min_level : null,
      valid_cert: v.valid_cert === true,
      gouvernorats: Array.isArray(v.gouvernorats) ? v.gouvernorats.filter((g): g is number => typeof g === "number") : null,
    };
  } catch {
    return null;
  }
}

/** Five classes of count, from none to the most of the result (the colour of a gouvernorat on the map). */
export function countClass(n: number, max: number): 0 | 1 | 2 | 3 | 4 {
  if (n <= 0 || max <= 0) return 0;
  return Math.min(4, Math.max(1, Math.ceil((n / max) * 4))) as 1 | 2 | 3 | 4;
}

/** The colour of each class on the map: slate for none, then the teal of "places and maps" from light to dark. */
export const COUNT_COLOURS = ["#94A3B8", "#99DCCF", "#4DB8A4", "#00806A", "#004D40"] as const;

export const inventoryKeys = {
  all: ["inventory"] as const,
  catalogue: ["inventory", "catalogue"] as const,
  overview: ["inventory", "overview"] as const,
  units: (g: number | null) => ["inventory", "units", g] as const,
  list: (entity: Entity, q: ListQuery) => ["inventory", entity, q] as const,
  revisions: (id: string) => ["inventory", "revisions", id] as const,
  search: (q: SearchQuery) => ["inventory", "search", q] as const,
  boundaries: ["inventory", "boundaries"] as const,
  transfers: ["inventory", "transfers"] as const,
  profiles: ["inventory", "import-profiles"] as const,
};

/** "2 000 L · 4x4": the specifications of a vehicle or a stock line, as the catalogue names them. */
export function specText(
  specs: Record<string, SpecValue>,
  category: Category | undefined,
  lang: keyof Names,
  number: (n: number) => string,
  yes: string,
): string {
  const defs = category?.specs ?? [];
  return defs
    .filter((d) => specs[d.key] !== undefined && specs[d.key] !== false)
    .map((d) => {
      const v = specs[d.key];
      return typeof v === "boolean" ? `${d.name[lang]}: ${yes}` : `${number(v as number)} ${d.unit}`.trim();
    })
    .join(" · ");
}

const I = "/api/v1/staff/inventory";
const enc = encodeURIComponent;

function filenameOf(response: Response, fallback: string): string {
  const match = /filename="([^"]+)"/.exec(response.headers.get("Content-Disposition") ?? "");
  return match?.[1] ?? fallback;
}

function listQuery(q: ListQuery, key: "category" | "skill" = "category") {
  return { gouvernorat: q.gouvernorat, unit_id: q.unit, [key]: q.category };
}

/** The step of a specification by its unit: litres of a tank by 500, a flow by 100, the rest by one. */
export function specStep(unit: string): number {
  if (unit === "L") return 500;
  if (unit === "L/min") return 100;
  return 1;
}

export function inventoryApi(api: ApiClient) {
  return {
    inventoryCatalogue: (signal?: AbortSignal) => api.request<Catalogue>(`${I}/catalogue`, { signal }),
    createCategory: (body: CategoryBody) => api.request<Category>(`${I}/catalogue`, { method: "POST", body }),
    updateCategory: (key: string, body: CategoryPatch) =>
      api.request<Category>(`${I}/catalogue/${enc(key)}`, { method: "PATCH", body }),
    inventoryOverview: (signal?: AbortSignal) => api.request<Overview>(`${I}/overview`, { signal }),
    inventoryUnits: (gouvernorat: number | null, signal?: AbortSignal) =>
      api.request<{ items: UnitRow[] }>(`${I}/units`, { query: { gouvernorat }, signal }),
    verifyUnit: (id: string) => api.request<UnitRow>(`${I}/units/${enc(id)}/verify`, { method: "POST", body: {} }),
    vehicles: (q: ListQuery, signal?: AbortSignal) =>
      api.request<Listing<Vehicle>>(`${I}/vehicles`, { query: listQuery(q), signal }),
    saveVehicle: (id: string | null, body: VehicleBody) =>
      id
        ? api.request<Vehicle>(`${I}/vehicles/${enc(id)}`, { method: "PATCH", body })
        : api.request<Vehicle>(`${I}/vehicles`, { method: "POST", body }),
    deleteVehicle: (id: string, reason: string) =>
      api.request<undefined>(`${I}/vehicles/${enc(id)}`, { method: "DELETE", body: { reason } }),
    stock: (q: ListQuery, signal?: AbortSignal) =>
      api.request<Listing<StockLine>>(`${I}/stock`, { query: listQuery(q), signal }),
    saveStock: (id: string | null, body: StockBody) =>
      id
        ? api.request<StockLine>(`${I}/stock/${enc(id)}`, { method: "PATCH", body })
        : api.request<StockLine>(`${I}/stock`, { method: "POST", body }),
    deleteStock: (id: string, reason: string) =>
      api.request<undefined>(`${I}/stock/${enc(id)}`, { method: "DELETE", body: { reason } }),
    agents: (q: ListQuery, signal?: AbortSignal) =>
      api.request<AgentListing>(`${I}/agents`, { query: listQuery(q, "skill"), signal }),
    saveAgent: (id: string | null, body: AgentBody) =>
      id
        ? api.request<Agent>(`${I}/agents/${enc(id)}`, { method: "PATCH", body })
        : api.request<Agent>(`${I}/agents`, { method: "POST", body }),
    transfers: (signal?: AbortSignal) => api.request<Transfer[]>(`${I}/transfers`, { signal }),
    requestTransfer: (agentId: string, body: TransferBody) =>
      api.request<Transfer>(`${I}/agents/${enc(agentId)}/transfers`, { method: "POST", body }),
    acceptTransfer: (id: string, unitId: string, reason: string) =>
      api.request<Transfer>(`${I}/transfers/${enc(id)}/accept`, { method: "POST", body: { unit_id: unitId, reason } }),
    refuseTransfer: (id: string, reason: string) =>
      api.request<Transfer>(`${I}/transfers/${enc(id)}/refuse`, { method: "POST", body: { reason } }),
    cancelTransfer: (id: string, reason: string) =>
      api.request<Transfer>(`${I}/transfers/${enc(id)}/cancel`, { method: "POST", body: { reason } }),
    deleteAgent: (id: string, reason: string) =>
      api.request<undefined>(`${I}/agents/${enc(id)}`, { method: "DELETE", body: { reason } }),
    inventoryRevisions: (entityId: string, signal?: AbortSignal) =>
      api.request<{ items: InventoryRevision[] }>(`${I}/revisions`, { query: { entity_id: entityId }, signal }),
    importInventory: (
      file: File,
      gouvernorat: number | null,
      entity: Entity | null,
      apply: boolean,
      reason = "",
      options: ImportOptions = {},
    ) =>
      api.request<InventoryImport>(`${I}/imports`, {
        method: "POST",
        query: {
          file_name: file.name,
          gouvernorat,
          entity,
          apply,
          reason: apply ? reason : undefined,
          profile: options.profile ?? undefined,
          mapping: options.mapping && Object.keys(options.mapping).length > 0 ? JSON.stringify(options.mapping) : undefined,
        },
        rawBody: file,
      }),
    importProfiles: (signal?: AbortSignal) => api.request<ImportProfile[]>(`${I}/import-profiles`, { signal }),
    saveImportProfile: (body: ImportProfileBody) =>
      api.request<ImportProfile>(`${I}/import-profiles`, { method: "POST", body }),
    deleteImportProfile: (id: string) =>
      api.request<undefined>(`${I}/import-profiles/${enc(id)}`, { method: "DELETE" }),
    inventoryTemplate: async (gouvernorat: number | null): Promise<Download> => {
      const response = await api.requestRaw(`${I}/template`, { query: { gouvernorat }, accept: "*/*" });
      return { blob: await response.blob(), filename: filenameOf(response, "inventory.xlsx") };
    },
    searchInventory: (body: SearchQuery, signal?: AbortSignal) =>
      api.request<SearchResult>(`${I}/search`, { method: "POST", body, signal }),
    inventoryBoundaries: (signal?: AbortSignal) => api.request<FeatureCollection>(`${I}/boundaries`, { signal }),
    exportSearch: (body: SearchQuery, format: ExportFormat): Promise<Download> =>
      fetchExport(api, `${I}/search/export`, format, `inventory-search-${body.what}`, { method: "POST", body }),
    exportInventory: (entity: Entity, gouvernorat: number | null, format: ExportFormat): Promise<Download> =>
      fetchExport(api, `${I}/export`, format, `inventory-${entity}`, { query: { entity, gouvernorat } }),
  };
}
