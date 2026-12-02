/**
 * OS11 package B (Yamen 2026-11-19): the odometer and its correction, the oil changes and their reminders, the fuel
 * vouchers and refuels, the consumption and the costs of the vehicles (`/api/v1/staff/tracking`). Each directorate sees
 * its own vehicles; the central room and the inspector general see all; the system administrator grants or hides every
 * tab and button. The «oil» layer of the interactive map shows the vehicles whose oil change is due or overdue.
 */
import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import type { MapPoi } from "../components/MapView";
import { useServices } from "../context/services";
import type { ApiClient, QueryValue } from "./api";
import { fetchExport, fileOf, type ExportFormat } from "./exports";
import type { Download } from "./layersApi";

const T = "/api/v1/staff/tracking";

export interface Period {
  start?: string;
  end?: string;
  gouvernorat?: number | null;
}

function q(p: { [key: string]: QueryValue }): Record<string, QueryValue> {
  const out: Record<string, QueryValue> = {};
  for (const [k, v] of Object.entries(p)) if (v !== undefined && v !== null && v !== "") out[k] = v;
  return out;
}

export interface BoardRow {
  id: string;
  label: string;
  code: string | null;
  kind: string;
  unit_name: string;
  gouvernorat_code: number;
  positioning: "gps" | "phone" | "none";
  tracked: boolean;
  corrected: boolean;
  location: { lat: number; lon: number } | null;
  location_at: string | null;
  location_source: "tracker" | "phone" | null;
  odometer_start: number | null;
  odometer_end: number | null;
  km: number | null;
  km_day: number | null;
}

export interface OdoFix {
  id: string;
  resource_id: string;
  label: string;
  code: string | null;
  kind: string;
  gouvernorat_code: number;
  read_at: string;
  tracker_km: number;
  offset_km: number;
  correct_km: number;
  reason: string;
  created_by_name: string | null;
  created_at: string;
}

export type OilState = "over" | "due" | "ok" | "unregistered" | "no_odometer";
export const OIL_TONE: Record<OilState, string> = {
  over: "red",
  due: "amber",
  ok: "green",
  unregistered: "slate",
  no_odometer: "slate",
};

export interface OilRow {
  id: string;
  label: string;
  code: string | null;
  kind: string;
  profile: "car" | "truck";
  unit_name: string;
  gouvernorat_code: number;
  tracked: boolean;
  corrected: boolean;
  odometer_km: number | null;
  plan_km: number;
  registered: boolean;
  last_on: string | null;
  last_km: number | null;
  since_km: number | null;
  left_km: number | null;
  days_left: number | null;
  state: OilState;
  next_reminder_km: number | null;
  over_since: string | null;
  central: boolean;
  read_on: string | null;
  reading_old: boolean;
  location: { lat: number; lon: number; at_unit: boolean } | null;
}

export interface OilSummaryRow {
  gouvernorat_code: number;
  vehicles: number;
  over: number;
  soon: number;
  unregistered: number;
  car_l: number;
  truck_l: number;
  central: number;
}

export interface OilChange {
  id: string;
  resource_id: string;
  done_on: string;
  odometer_km: number;
  plan_km: number;
  grade: string | null;
  litres: number | null;
  cost: number | null;
  note: string | null;
  created_by_name: string | null;
  created_at: string;
}

export interface OilBody {
  done_on?: string;
  odometer_km?: number | null;
  plan_km?: number | null;
  grade?: string | null;
  litres?: number | null;
  cost?: number | null;
  note?: string | null;
}

export type VoucherState = "issued" | "late" | "used" | "cancelled";
export const VOUCHER_STATES: readonly VoucherState[] = ["issued", "late", "used", "cancelled"];
export const VOUCHER_TONE: Record<VoucherState, string> = { issued: "sky", late: "amber", used: "green", cancelled: "slate" };

export interface Voucher {
  id: string;
  number: string;
  gouvernorat_code: number;
  resource_id: string;
  label: string;
  code: string | null;
  kind: string;
  unit_name: string;
  litres: number;
  fuel_type: string;
  issued_on: string;
  issued_by_name: string | null;
  state: VoucherState;
  used_on: string | null;
  litres_given: number | null;
  odometer_km: number | null;
  cost: number | null;
  station: string | null;
  used_by_name: string | null;
  cancel_reason: string | null;
}

export interface RefuelBody {
  resource_id: string;
  litres_given: number;
  used_on?: string;
  odometer_km?: number | null;
  station?: string | null;
}

export interface FuelRow {
  id: string;
  label: string;
  code: string | null;
  kind: string;
  unit_name: string;
  gouvernorat_code: number;
  tracked: boolean;
  corrected: boolean;
  vouchers: number;
  litres: number;
  km: number | null;
  l100: number | null;
  norm: number | null;
  deviation_pct: number | null;
  cost: number;
  fuel_type: string;
}

export type AnomalyKind = "over_tank" | "no_move" | "over_norm" | "old_reading" | "late_voucher";
export interface Anomaly {
  level: "red" | "amber";
  kind: AnomalyKind;
  resource_id: string;
  label: string;
  code: string | null;
  number?: string | null;
  on?: string | null;
  litres?: number | null;
  tank_l?: number | null;
  l100?: number | null;
  norm?: number | null;
  deviation_pct?: number | null;
  read_on?: string | null;
  days?: number | null;
}

export interface FuelOut {
  rows: FuelRow[];
  anomalies: Anomaly[];
  litres: number;
  cost: number;
  price: number;
  fuels: FuelTotal[];
}

export interface CostRow {
  id: string;
  label: string;
  code: string | null;
  kind: string;
  unit_name: string;
  gouvernorat_code: number;
  fuel: number;
  oil: number;
  maintenance: number;
  parts: number;
  total: number;
  km: number | null;
  per_km: number | null;
  previous: number;
  change_pct: number | null;
  /** What the vehicle did in the period (Yamen 2026-11-30). */
  interventions: number;
  missions: number;
  consumables: Record<string, number>;
  repairs: number;
  spare_parts: { name: string; ref: string | null; unit: string | null; qty: number }[];
}

export interface CostsOut {
  start: string;
  end: string;
  cmp_start: string;
  cmp_end: string;
  rows: CostRow[];
  totals: {
    fuel: number;
    oil: number;
    maintenance: number;
    parts: number;
    total: number;
    previous: number;
    km: number;
    per_km: number | null;
    interventions: number;
    missions: number;
    repairs: number;
  };
}

export interface KindRule {
  kind: string;
  oil_km: number | null;
  fuel_l100: number | null;
  /** The norm of an engine or pump in litres per hour (Yamen 2026-11-30). */
  fuel_lh?: number | null;
  tank_l: number | null;
  /** The fuel of this type of vehicle (a key of `fuel_types`); null: gasoil. */
  fuel_type?: string | null;
}

/** A kind of fuel and the price of its litre (Yamen 2026-11-30: gasoil, gasoil 50, petrol and others). */
export interface FuelType {
  key: string;
  name: { ar: string; fr?: string | null; en?: string | null };
  price: number;
  sort: number;
  active: boolean;
  builtin: boolean;
}

/** The litres and their cost of one kind of fuel. */
export interface FuelTotal {
  fuel_type: string;
  price: number;
  litres: number;
  cost: number;
}

export interface FleetSettings {
  oil_default_km: number;
  oil_first_km: number;
  oil_step_km: number;
  oil_car_l: number;
  oil_truck_l: number;
  fuel_price: number;
  voucher_late_days: number;
  reading_days: number;
  central_over_days: number;
  /** The fuel month: above this gap between the km written and the GPS a line waits for a decision; under this
   * coverage of the month by the tracker the GPS does not count. */
  gap_pct: number;
  coverage_pct: number;
  updated_by_name: string | null;
  rules: KindRule[];
  /** The kinds of fuel and their prices; `fuel_price` above is gasoil's. */
  fuel_types: FuelType[];
}

export type FleetSettingsBody = Partial<Omit<FleetSettings, "updated_by_name">>;

/** Every query of package B starts with ["tracking"], so the sync kind «upkeep» reloads them together. */
export const upkeepKeys = {
  odometer: (p: Period) => ["tracking", "odometer", p] as const,
  fixes: (id?: string) => ["tracking", "odometer-fixes", id ?? null] as const,
  oil: (g: number | null) => ["tracking", "oil", g] as const,
  oilSummary: ["tracking", "oil-summary"] as const,
  oilHistory: (id: string) => ["tracking", "oil-history", id] as const,
  oilLayer: ["tracking", "oil-layer"] as const,
  vouchers: (p: Period, state: VoucherState | null) => ["tracking", "vouchers", p, state] as const,
  fuel: (p: Period) => ["tracking", "fuel", p] as const,
  costs: (p: Period) => ["tracking", "costs", p] as const,
  settings: ["tracking", "fleet-settings"] as const,
  fuelMonth: (month: string, g: number | null) => ["tracking", "fuel-month", month, g] as const,
  fuelConsumption: (month: string, g: number | null) => ["tracking", "fuel-consumption", month, g] as const,
  cards: (p: CardPeriod, g: number | null) => ["tracking", "cards", p, g] as const,
  cardMoves: (p: CardPeriod, g: number | null) => ["tracking", "card-moves", p, g] as const,
  cardsOverview: (p: CardPeriod, govs: number[]) => ["tracking", "cards-overview", p, govs] as const,
};

// ---------------------------------------------------------------- the Agilis cards (Yamen 2026-11-30)

/** A month of a year, the whole year (month null), or the days between two dates (start and end, both included). */
export interface CardPeriod {
  year: number;
  month: number | null;
  start?: string;
  end?: string;
}
export type CardState = "negative" | "low" | "ok";
export const CARD_TONE: Record<CardState, string> = { negative: "red", low: "amber", ok: "green" };
export interface CardRow {
  id: string;
  card_no: string | null;
  code: string | null;
  label: string;
  kind: string;
  unit_name: string;
  fuel_type: string;
  tracked: boolean;
  followed: boolean;
  opening: number;
  topups: number;
  returns: number;
  spent: number;
  litres: number;
  refuels: number;
  closing: number;
  interventions: number;
  km_gps: number | null;
  km_written: number | null;
  state: CardState;
}
export interface CardMonth {
  month: string;
  loads: number;
  topups: number;
  returns: number;
  spent: number;
  litres: number;
}
export interface CardsBoard {
  gouvernorat_code: number;
  start: string;
  end: string;
  kind: "month" | "year" | "range";
  main: CardMain;
  rows: CardRow[];
  spent: number;
  litres: number;
  cards_balance: number;
  interventions: number;
  km_gps: number;
  km_written: number;
  months: CardMonth[];
  low_dt: number;
}
/** What the overview adds up for a directorate, a unit or every directorate (Yamen 2026-11-30). */
export interface CardTotals {
  vehicles: number;
  followed: number;
  low: number;
  negative: number;
  topups: number;
  spent: number;
  litres: number;
  refuels: number;
  cards_balance: number;
  interventions: number;
  km_gps: number;
  km_written: number;
  km: number;
  stops: number;
  stop_hours: number;
  stops_open: number;
  repairs: number;
  oil_changes: number;
  oil_cost: number;
  maintenance_cost: number;
  total_cost: number;
  per_intervention: number | null;
  per_100km: number | null;
}
export interface CardMain {
  card_no?: string | null;
  opening: number;
  loads: number;
  topups: number;
  returns: number;
  closing: number;
}
export interface CardDirectorate extends CardTotals {
  gouvernorat_code: number;
  main: CardMain;
}
export interface CardUnit extends CardTotals {
  unit_id: string;
  unit_name: string;
  gouvernorat_code: number;
}
export interface RankedVehicle {
  id: string;
  card_no: string | null;
  unit_id: string;
  topups: number;
  code: string | null;
  label: string;
  kind: string;
  unit_name: string;
  gouvernorat_code: number;
  fuel_type: string;
  spent: number;
  litres: number;
  refuels: number;
  closing: number;
  interventions: number;
  state: CardState;
  km: number | null;
  stops: number;
  repairs: number;
  oil_changes: number;
  oil_cost: number;
  maintenance_cost: number;
  per_intervention: number | null;
  per_100km: number | null;
}
export interface CardsOverview {
  start: string;
  end: string;
  kind: "month" | "year" | "range";
  total: CardTotals & { main: CardMain };
  directorates: CardDirectorate[];
  units: CardUnit[];
  stats: { units_most: CardUnit[]; units_least: CardUnit[]; vehicles_most: RankedVehicle[]; vehicles_least: RankedVehicle[]; idle_vehicles: number };
  vehicles: RankedVehicle[];
  months: CardMonth[];
  low_dt: number;
}
export interface CardNumberBody {
  gouvernorat?: number | null;
  resource_id?: string | null;
  card_no: string | null;
}
export type CardMoveKind = "load" | "topup" | "return" | "opening";
export interface CardMove {
  id: string;
  kind: CardMoveKind;
  resource_id: string | null;
  vehicle: string | null;
  unit_name: string | null;
  on_date: string;
  amount: number;
  note: string | null;
  state: "active" | "cancelled";
  cancel_reason: string | null;
  created_by_name: string | null;
  created_at: string;
}
export interface CardLoadBody {
  gouvernorat?: number | null;
  on_date: string;
  amount: number;
  note?: string | null;
}
export interface CardTopupBody {
  resource_id: string;
  kind: "topup" | "return" | "opening";
  on_date: string;
  amount: number;
  note?: string | null;
}

// ---------------------------------------------------------------- the fuel month (Yamen 2026-11-30)

export type FuelLineStatus = "match" | "dispute" | "decided" | "no_gps" | "idle" | "out";

export interface FuelLine {
  resource_id: string;
  label: string;
  code: string | null;
  kind: string;
  unit_id: string;
  unit_name: string;
  tracked: boolean;
  km_declared: number | null;
  km_gps: number | null;
  coverage: number | null;
  gap_pct: number | null;
  km_kept: number | null;
  hours: number | null;
  refuel_l: number;
  tank_start_l: number | null;
  tank_start_typed: boolean;
  tank_end_l: number | null;
  litres: number | null;
  cost: number | null;
  status: FuelLineStatus;
  out_reason: string | null;
  decided_km: number | null;
  decided_reason: string | null;
  decided_by_name: string | null;
  missions: number;
  l100: number | null;
  norm_l100: number | null;
  norm_lh: number | null;
  issues: string[];
  complete: boolean;
  /** Its fuel and the price of a litre, frozen when the month closes. */
  fuel_type: string;
  price: number;
}

export interface FuelMonth {
  gouvernorat_code: number;
  month: string;
  state: "open" | "closed";
  price: number;
  carry_in: number | null;
  carry_in_typed: boolean;
  allocation: number;
  extra: number;
  agilis_balance: number | null;
  gap_reason: string | null;
  litres: number;
  consumed: number;
  remaining: number | null;
  agilis_gap: number | null;
  blockers: string[];
  previous_open: boolean;
  closed_at: string | null;
  closed_by_name: string | null;
  gap_pct: number;
  coverage_pct: number;
  lines: FuelLine[];
  fuels: FuelTotal[];
  /** The official report (0145): its number, notes and signatures (the month before's when none typed yet). */
  report_no: string | null;
  notes: string | null;
  signatories: Signatory[];
}

export interface Signatory {
  title: string;
  name: string;
}

export interface FuelConsumption {
  month: string;
  state: "open" | "closed";
  litres: number;
  consumed: number;
  units: { unit_id: string; unit_name: string; vehicles: number; km: number; hours: number; litres: number; cost: number }[];
  interventions: {
    incident_id: string;
    title: string | null;
    category: string | null;
    at: string | null;
    vehicles: number;
    litres: number;
    cost: number;
    estimated: boolean;
  }[];
  outside_missions_l: number;
  fuels: FuelTotal[];
}

export interface FuelBudgetBody {
  month: string;
  gouvernorat?: number | null;
  carry_in?: number | null;
  allocation?: number | null;
  extra?: number | null;
  agilis_balance?: number | null;
  gap_reason?: string | null;
  report_no?: string | null;
  notes?: string | null;
  signatories?: Signatory[] | null;
}

export interface FuelTankBody {
  month: string;
  tank_start_l?: number | null;
  tank_end_l?: number | null;
  out_reason?: string | null;
}

export function upkeepApi(api: ApiClient) {
  return {
    odometerBoard: (p: Period, signal?: AbortSignal) => api.request<BoardRow[]>(`${T}/odometer`, { query: q({ ...p }), signal }),
    exportOdometer: (p: Period, format: ExportFormat): Promise<Download> =>
      fetchExport(api, `${T}/odometer/export`, format, "odometer", { query: q({ ...p }) }),
    odometerFixes: (resourceId?: string, signal?: AbortSignal) =>
      api.request<OdoFix[]>(`${T}/odometer/fixes`, { query: q({ resource_id: resourceId }), signal }),
    exportOdometerFixes: (format: ExportFormat): Promise<Download> =>
      fetchExport(api, `${T}/odometer/fixes/export`, format, "odometer-fixes"),
    fixOdometer: (resourceId: string, body: { correct_km: number; read_at?: string; reason: string }) =>
      api.request<OdoFix>(`${T}/vehicles/${encodeURIComponent(resourceId)}/odometer-fix`, { method: "POST", body }),
    oilBoard: (gouvernorat: number | null, signal?: AbortSignal) =>
      api.request<OilRow[]>(`${T}/oil`, { query: q({ gouvernorat }), signal }),
    exportOil: (gouvernorat: number | null, format: ExportFormat): Promise<Download> =>
      fetchExport(api, `${T}/oil/export`, format, "oil-changes", { query: q({ gouvernorat }) }),
    oilSummary: (signal?: AbortSignal) => api.request<OilSummaryRow[]>(`${T}/oil/summary`, { signal }),
    exportOilSummary: (format: ExportFormat): Promise<Download> =>
      fetchExport(api, `${T}/oil/summary/export`, format, "oil-summary"),
    oilHistory: (resourceId: string, signal?: AbortSignal) =>
      api.request<OilChange[]>(`${T}/vehicles/${encodeURIComponent(resourceId)}/oil`, { signal }),
    recordOil: (resourceId: string, body: OilBody) =>
      api.request<OilChange>(`${T}/vehicles/${encodeURIComponent(resourceId)}/oil`, { method: "POST", body }),
    editOil: (id: string, body: OilBody) => api.request<OilChange>(`${T}/oil/${encodeURIComponent(id)}`, { method: "PATCH", body }),
    deleteOil: (id: string) => api.request<unknown>(`${T}/oil/${encodeURIComponent(id)}`, { method: "DELETE" }),
    vouchers: (p: Period, state: VoucherState | null, signal?: AbortSignal) =>
      api.request<Voucher[]>(`${T}/vouchers`, { query: q({ ...p, state }), signal }),
    exportVouchers: (p: Period, state: VoucherState | null, format: ExportFormat): Promise<Download> =>
      fetchExport(api, `${T}/vouchers/export`, format, "fuel-vouchers", { query: q({ ...p, state }) }),
    issueVoucher: (body: { resource_id: string; litres: number; issued_on?: string }) =>
      api.request<Voucher>(`${T}/vouchers`, { method: "POST", body }),
    refuel: (id: string, body: RefuelBody) =>
      api.request<Voucher>(`${T}/vouchers/${encodeURIComponent(id)}/refuel`, { method: "POST", body }),
    cancelVoucher: (id: string, reason: string) =>
      api.request<Voucher>(`${T}/vouchers/${encodeURIComponent(id)}/cancel`, { method: "POST", body: { reason } }),
    /** The voucher printed: a document, PDF only. */
    voucherPdf: async (id: string, number: string): Promise<Download> => {
      const response = await api.requestRaw(`${T}/vouchers/${encodeURIComponent(id)}/pdf`, { accept: "application/pdf" });
      return { blob: await response.blob(), filename: fileOf(response, `voucher-${number}.pdf`) };
    },
    fuelBoard: (p: Period, signal?: AbortSignal) => api.request<FuelOut>(`${T}/fuel`, { query: q({ ...p }), signal }),
    exportFuel: (p: Period, format: ExportFormat): Promise<Download> =>
      fetchExport(api, `${T}/fuel/export`, format, "fuel", { query: q({ ...p }) }),
    costBoard: (p: Period, signal?: AbortSignal) => api.request<CostsOut>(`${T}/costs`, { query: q({ ...p }), signal }),
    exportCosts: (p: Period, format: ExportFormat): Promise<Download> =>
      fetchExport(api, `${T}/costs/export`, format, "vehicle-costs", { query: q({ ...p }) }),
    fuelMonth: (month: string, gouvernorat: number | null, signal?: AbortSignal) =>
      api.request<FuelMonth>(`${T}/fuel-month`, { query: q({ month, gouvernorat }), signal }),
    exportFuelMonth: (month: string, gouvernorat: number | null, format: ExportFormat): Promise<Download> =>
      fetchExport(api, `${T}/fuel-month/export`, format, `fuel-reconciliation-${month}`, { query: q({ month, gouvernorat }) }),
    fuelConsumption: (month: string, gouvernorat: number | null, signal?: AbortSignal) =>
      api.request<FuelConsumption>(`${T}/fuel-month/consumption`, { query: q({ month, gouvernorat }), signal }),
    exportFuelConsumption: (month: string, gouvernorat: number | null, by: "unit" | "intervention", format: ExportFormat): Promise<Download> =>
      fetchExport(api, `${T}/fuel-month/consumption/export`, format, `fuel-consumption-${by}-${month}`, {
        query: q({ month, gouvernorat, by }),
      }),
    fuelReport: (month: string, gouvernorat: number | null, fuel: string, format: "pdf" | "xlsx"): Promise<Download> =>
      fetchExport(api, `${T}/fuel-month/report`, format, `fuel-report-${fuel}-${month}`, { query: q({ month, gouvernorat, fuel }) }),
    saveFuelBudget: (body: FuelBudgetBody) => api.request<FuelMonth>(`${T}/fuel-month/budget`, { method: "PUT", body }),
    saveFuelTank: (resourceId: string, body: FuelTankBody) =>
      api.request<FuelMonth>(`${T}/fuel-month/vehicles/${encodeURIComponent(resourceId)}`, { method: "PUT", body }),
    decideFuel: (resourceId: string, body: { month: string; decided_km: number; reason: string }) =>
      api.request<FuelMonth>(`${T}/fuel-month/vehicles/${encodeURIComponent(resourceId)}/decision`, { method: "POST", body }),
    closeFuelMonth: (month: string, gouvernorat: number | null) =>
      api.request<FuelMonth>(`${T}/fuel-month/close`, { method: "POST", body: { month, gouvernorat } }),
    fuelCards: (p: CardPeriod, gouvernorat: number | null, signal?: AbortSignal) =>
      api.request<CardsBoard>(`${T}/cards`, { query: q({ ...cardQuery(p), gouvernorat }), signal }),
    exportFuelCards: (p: CardPeriod, gouvernorat: number | null, format: ExportFormat): Promise<Download> =>
      fetchExport(api, `${T}/cards/export`, format, `agilis-cards-${cardStem(p)}`, { query: q({ ...cardQuery(p), gouvernorat }) }),
    cardsOverview: (p: CardPeriod, gouvernorats: number[], signal?: AbortSignal) =>
      api.request<CardsOverview>(`${T}/cards/overview`, { query: q({ ...cardQuery(p), gouvernorats: gouvernorats.length ? gouvernorats : undefined }), signal }),
    exportCardsOverview: (p: CardPeriod, gouvernorats: number[], format: ExportFormat): Promise<Download> =>
      fetchExport(api, `${T}/cards/overview/export`, format, `agilis-overview-${cardStem(p)}`, {
        query: q({ ...cardQuery(p), gouvernorats: gouvernorats.length ? gouvernorats : undefined }),
      }),
    setCardNumber: (body: CardNumberBody) =>
      api.request<{ gouvernorat_code: number; resource_id: string | null; card_no: string | null }>(`${T}/cards/numbers`, { method: "PUT", body }),
    cardMoves: (p: CardPeriod, gouvernorat: number | null, signal?: AbortSignal) =>
      api.request<CardMove[]>(`${T}/cards/movements`, { query: q({ ...cardQuery(p), gouvernorat }), signal }),
    exportCardMoves: (p: CardPeriod, gouvernorat: number | null, format: ExportFormat): Promise<Download> =>
      fetchExport(api, `${T}/cards/movements/export`, format, `agilis-movements-${cardStem(p)}`, {
        query: q({ ...cardQuery(p), gouvernorat }),
      }),
    loadMainCard: (body: CardLoadBody) => api.request<CardMove>(`${T}/cards/loads`, { method: "POST", body }),
    topupCard: (body: CardTopupBody) => api.request<CardMove>(`${T}/cards/topups`, { method: "POST", body }),
    cancelCardMove: (id: string, reason: string) =>
      api.request<CardMove>(`${T}/cards/movements/${encodeURIComponent(id)}/cancel`, { method: "POST", body: { reason } }),
    fleetSettings: (signal?: AbortSignal) => api.request<FleetSettings>(`${T}/settings`, { signal }),
    saveFleetSettings: (body: FleetSettingsBody) => api.request<FleetSettings>(`${T}/settings`, { method: "PUT", body }),
  };
}

function cardStem(p: CardPeriod): string {
  if (p.start && p.end) return `${p.start.replaceAll("-", "")}-${p.end.replaceAll("-", "")}`;
  return p.month ? `${p.year}-${String(p.month).padStart(2, "0")}` : String(p.year);
}

/** The query of a period: the two dates when given, else the month or the year. */
function cardQuery(p: CardPeriod): { [key: string]: QueryValue } {
  return p.start && p.end ? { start: p.start, end: p.end } : { year: p.year, month: p.month };
}

/** Today in the browser's calendar, as YYYY-MM-DD. */
export function isoDay(d = new Date()): string {
  const local = new Date(d.getTime() - d.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 10);
}

/** The same day ``days`` earlier. */
export function daysBefore(day: string, days: number): string {
  const d = new Date(`${day}T12:00:00`);
  d.setDate(d.getDate() - days);
  return isoDay(d);
}

const DROP = "M12 2C8 8 5 11.5 5 15a7 7 0 0 0 14 0c0-3.5-3-7-7-13z";
const COLOUR: Record<"over" | "due", string> = { over: "#B3121A", due: "#B45309" };

/**
 * The «oil» layer of the interactive map: the vehicles whose oil change is due or overdue, at their last tracker
 * position or at their unit. A vehicle already drawn by the vehicles layer is left to it (its card shows the oil).
 */
export function useOilLayer(enabled: boolean, drawnElsewhere: ReadonlySet<string>): { pois: MapPoi[]; isError: boolean } {
  const { api } = useServices();
  const { t } = useTranslation();
  const query = useQuery({
    queryKey: upkeepKeys.oilLayer,
    enabled,
    refetchInterval: 300_000,
    queryFn: ({ signal }) => api.oilBoard(null, signal),
  });
  return useMemo(() => {
    const rows = enabled && query.data ? query.data : [];
    const pois: MapPoi[] = [];
    for (const r of rows) {
      if ((r.state !== "over" && r.state !== "due") || !r.location || drawnElsewhere.has(r.id)) continue;
      pois.push({
        id: `oil-${r.id}`,
        lat: r.location.lat,
        lon: r.location.lon,
        kind: "place",
        title: [r.code, r.label].filter(Boolean).join(" · "),
        subtitle: t(`upkeep.oil.state.${r.state}`),
        href: `/fleet/tracking/oil?vehicle=${encodeURIComponent(r.id)}`,
        iconPath: DROP,
        colour: COLOUR[r.state],
        details: [
          r.left_km !== null && r.left_km < 0
            ? t("upkeep.oil.overBy", { km: -r.left_km })
            : t("upkeep.oil.leftKm", { km: r.left_km ?? 0 }),
          r.location.at_unit ? t("upkeep.oil.atUnit", { unit: r.unit_name }) : r.unit_name,
        ],
      });
    }
    return { pois, isError: query.isError };
  }, [enabled, query.data, query.isError, drawnElsewhere, t]);
}

/** The kinds of fuel (from the fleet settings) and the name of one in the reader's language; a key unknown to the
 * reader shows as it is. */
export function useFuelTypes(enabled = true): { types: FuelType[]; nameOf: (key: string | null | undefined) => string } {
  const { api } = useServices();
  const { i18n } = useTranslation();
  const q = useQuery({ queryKey: upkeepKeys.settings, queryFn: ({ signal }) => api.fleetSettings(signal), enabled, staleTime: 60_000 });
  return useMemo(() => {
    const types = q.data?.fuel_types ?? [];
    const lang = i18n.language as "ar" | "fr" | "en";
    const byKey = new Map(types.map((f) => [f.key, f]));
    const nameOf = (key: string | null | undefined) => {
      if (!key) return "";
      const f = byKey.get(key);
      return f ? (f.name[lang] ?? f.name.ar) : key;
    };
    return { types, nameOf };
  }, [q.data, i18n.language]);
}
