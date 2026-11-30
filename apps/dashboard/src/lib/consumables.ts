import { useQuery } from "@tanstack/react-query";
import { fetchExport, type ExportFormat } from "./exports";
import { useServices } from "../context/services";
import type { ApiClient } from "./api";
import type { Download } from "./layersApi";

/**
 * OS6 (docs/phase-os6/design-os6.md): the consumables on the vehicles and their expiry. The standard kit of each
 * vehicle type, the lots on a vehicle (quantity, batch, expiry), its kit state, the restock requests and the
 * regional view. The system administrator reveals or withdraws it from the permissions page (feature «consumables»).
 */

export type KitState = "complete" | "short" | "essential_short";
export type ItemState = "ok" | "expiring" | "short";
export const KIT_TONE: Readonly<Record<KitState, string>> = {
  complete: "green",
  short: "amber",
  essential_short: "red",
};
export const ITEM_TONE: Readonly<Record<ItemState, string>> = { ok: "green", expiring: "amber", short: "red" };

type Names = Record<string, string>;

export interface KitItem {
  key: string;
  name: Names;
  unit: Names;
  expires: boolean;
  record_key: string | null;
  per_unit: number;
  simulated: boolean;
}

export interface StandardRow {
  item_key: string;
  min_qty: number;
  full_qty: number;
  essential: boolean;
}

export interface Standard {
  category_key: string;
  rows: StandardRow[];
  simulated: boolean;
}

export interface KitItems {
  items: KitItem[];
  standards: Standard[];
  warn_days: number;
  can_edit_standard: boolean;
}

export interface KitLot {
  id: string;
  qty: number;
  batch: string | null;
  expires_on: string | null;
  expired: boolean;
  days: number | null;
}

export interface KitLine {
  item_key: string;
  min_qty: number;
  full_qty: number;
  essential: boolean;
  qty: number;
  expired: number;
  state: ItemState;
  next_expiry: string | null;
  lots: KitLot[];
}

export interface KitStateRow {
  vehicle_id: string;
  state: KitState | null;
  short: number;
  expiring: number;
  families: string[];
  ready: boolean;
}

export type KitEventKind = "consumed" | "restocked" | "withdrawn" | "corrected" | "checked" | "warned";

export interface KitEvent {
  id: string;
  kind: KitEventKind;
  item_key: string | null;
  qty: number;
  gap: number;
  batch: string | null;
  expires_on: string | null;
  assignment_id: string | null;
  incident_category: string | null;
  reason: string | null;
  details: Record<string, unknown>;
  created_by_name: string | null;
  created_at: string;
}

export interface RestockRequest {
  id: string;
  vehicle_id: string;
  vehicle_label: string;
  unit_name: string;
  gouvernorat_code: number;
  items: Record<string, number>;
  essential: boolean;
  sources: Record<string, unknown>[];
  opened_at: string;
}

export interface VehicleKit {
  vehicle_id: string;
  label: string;
  category_key: string | null;
  state: KitState | null;
  items: KitLine[];
  events: KitEvent[];
  request: RestockRequest | null;
  can_manage: boolean;
  warn_days: number;
}

export interface ExpiringLot {
  lot_id: string;
  vehicle_id: string;
  vehicle_label: string;
  unit_name: string;
  item_key: string;
  qty: number;
  batch: string | null;
  expires_on: string;
  days: number;
}

export interface KitUsage {
  incident_category: string;
  item_key: string;
  qty: number;
}

export interface KitOverview {
  vehicles: number;
  complete: number;
  short: number;
  essential_short: number;
  expiring_lots: number;
  expiring: ExpiringLot[];
  requests: RestockRequest[];
  usage: KitUsage[];
  month: string;
  warn_days: number;
  can_manage: boolean;
}

/** The general inventory by unit for a month, for analytical accounting (Yamen 2026-11-16). */
export interface UnitAccount {
  unit_id: string;
  unit_name: string;
  gouvernorat_code: number;
  vehicles: number;
  missions: number;
  distance_km: number;
  without_odometer: number;
  record: Record<string, number>;
  kit_used: Record<string, number>;
  kit_restocked: Record<string, number>;
  kit_gap: Record<string, number>;
  /** The fuel of its missions (Yamen 2026-11-30); null when the administrator withholds «consumables.fuel». */
  fuel_l: number | null;
  fuel_norm_l: number | null;
  fuel_cost: number | null;
  without_fuel: number | null;
  /** The consumables at their unit prices and the estimated cost (Yamen 2026-11-30); absent when withheld. */
  consumables_cost?: number | null;
  cost?: number | null;
  unpriced?: number | null;
}

/** The fuel of one intervention: the sum of its vehicles' missions. */
export interface IncidentFuel {
  incident_id: string;
  title: string | null;
  category: string | null;
  at: string;
  vehicles: number;
  distance_km: number;
  fuel_l: number;
  fuel_cost: number;
  without_fuel: number;
  consumables_cost?: number | null;
  cost?: number | null;
}

export interface Accounting {
  month: string;
  units: UnitAccount[];
  missions: number;
  distance_km: number;
  without_odometer: number;
  fuel_price: number | null;
  fuel_l: number | null;
  fuel_cost: number | null;
  without_fuel: number | null;
  incidents: IncidentFuel[] | null;
  /** Yamen 2026-11-30: the estimated cost of the consumables and of everything, in dinars; absent when withheld. */
  consumables_cost?: number | null;
  cost?: number | null;
  unpriced?: number | null;
}

/** The price of one unit of each consumable, set by the maintenance department and read by everyone else. */
export interface UnitPrices {
  rows: { key: string; kind: "item" | "record"; name: Record<string, string>; unit: Record<string, string>; unit_price: number | null; updated_at?: string | null }[];
  fuel_price: number;
  /** Each kind of fuel and its price, set in the fleet settings; `fuel_price` is gasoil's. */
  fuels: { key: string; name: Record<string, string>; price: number; active: boolean }[];
  can_edit: boolean;
}

export interface LotBody {
  item_key: string;
  qty: number;
  batch?: string | null;
  expires_on?: string | null;
  note?: string | null;
}

const C = "/api/v1/staff/consumables";
const enc = encodeURIComponent;

export const kitKeys = {
  all: ["consumables"] as const,
  items: ["consumables", "items"] as const,
  states: (gouvernorat: number | null) => ["consumables", "states", gouvernorat] as const,
  vehicle: (id: string) => ["consumables", "vehicle", id] as const,
  overview: (gouvernorat: number | null, month: string | null) => ["consumables", "overview", gouvernorat, month] as const,
  prices: ["consumables", "prices"] as const,
  accounting: (gouvernorat: number | null, month: string | null) =>
    ["consumables", "accounting", gouvernorat, month] as const,
};

export function consumablesApi(api: ApiClient) {
  return {
    kitItems: (signal?: AbortSignal) => api.request<KitItems>(`${C}/items`, { signal }),
    saveKitStandard: (category: string, rows: StandardRow[]) =>
      api.request<Standard>(`${C}/standard/${enc(category)}`, { method: "PUT", body: { rows } }),
    kitStates: (gouvernorat: number | null, signal?: AbortSignal) =>
      api.request<{ items: KitStateRow[] }>(`${C}/vehicles`, { query: { gouvernorat: gouvernorat ?? undefined }, signal }),
    vehicleKit: (id: string, signal?: AbortSignal) => api.request<VehicleKit>(`${C}/vehicles/${enc(id)}`, { signal }),
    addKitLot: (id: string, body: LotBody) =>
      api.request<VehicleKit>(`${C}/vehicles/${enc(id)}/lots`, { method: "POST", body }),
    correctKitLot: (lot: string, qty: number, reason: string) =>
      api.request<VehicleKit>(`${C}/lots/${enc(lot)}`, { method: "PATCH", body: { qty, reason } }),
    removeKitLot: (lot: string, reason: string) =>
      api.request<VehicleKit>(`${C}/lots/${enc(lot)}`, { method: "DELETE", body: { reason } }),
    kitOverview: (q: { gouvernorat: number | null; month: string | null }, signal?: AbortSignal) =>
      api.request<KitOverview>(`${C}/overview`, {
        query: { gouvernorat: q.gouvernorat ?? undefined, month: q.month ?? undefined },
        signal,
      }),
    kitAccounting: (q: { gouvernorat: number | null; month: string | null }, signal?: AbortSignal) =>
      api.request<Accounting>(`${C}/accounting`, {
        query: { gouvernorat: q.gouvernorat ?? undefined, month: q.month ?? undefined },
        signal,
      }),
    kitPrices: (signal?: AbortSignal) => api.request<UnitPrices>(`${C}/prices`, { signal }),
    saveKitPrices: (body: { items?: Record<string, number | null>; records?: Record<string, number | null> }) =>
      api.request<UnitPrices>(`${C}/prices`, { method: "PUT", body }),
    kitPricesExport: (format: ExportFormat): Promise<Download> => fetchExport(api, `${C}/prices/export`, format, "unit-prices"),
    kitAccountingExport: (q: { gouvernorat: number | null; month: string | null }, format: ExportFormat): Promise<Download> =>
      fetchExport(api, `${C}/accounting/export`, format, "consumables", {
        query: { gouvernorat: q.gouvernorat ?? undefined, month: q.month ?? undefined },
      }),
  };
}

/** The kit state of every vehicle in scope, by vehicle id (the fleet's column, the coverage and the room). */
export function useKitStates(gouvernorat: number | null, enabled: boolean): Map<string, KitStateRow> | null {
  const { api } = useServices();
  const q = useQuery({
    queryKey: kitKeys.states(gouvernorat),
    queryFn: ({ signal }) => api.kitStates(gouvernorat, signal),
    enabled,
    staleTime: 60_000,
  });
  if (!enabled || !q.data) return null;
  return new Map(q.data.items.map((s) => [s.vehicle_id, s]));
}

/** The national list of items, by key. */
export function useKitItems(enabled = true) {
  const { api } = useServices();
  return useQuery({ queryKey: kitKeys.items, queryFn: ({ signal }) => api.kitItems(signal), enabled, staleTime: 300_000 });
}

/** An item's name in the language shown (Arabic as the fallback). */
export function itemName(items: readonly KitItem[] | undefined, key: string, lang: string): string {
  const it = items?.find((i) => i.key === key);
  return it ? (it.name[lang] ?? it.name.ar ?? key) : key;
}

export function itemUnit(items: readonly KitItem[] | undefined, key: string, lang: string): string {
  const it = items?.find((i) => i.key === key);
  return it ? (it.unit[lang] ?? it.unit.ar ?? "") : "";
}

/** Per SNACR family: the ready vehicles short of their kit, and those short of an essential item. */
export function kitByFamily(states: ReadonlyMap<string, KitStateRow> | null): Record<string, { short: number; essential: number }> {
  const out: Record<string, { short: number; essential: number }> = {};
  if (!states) return out;
  for (const s of states.values()) {
    if (!s.ready) continue;
    for (const f of s.families) {
      const cell = (out[f] ??= { short: 0, essential: 0 });
      if (s.state === "short") cell.short += 1;
      if (s.state === "essential_short") cell.essential += 1;
    }
  }
  return out;
}
