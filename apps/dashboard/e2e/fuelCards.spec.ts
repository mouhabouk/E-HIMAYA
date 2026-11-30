/**
 * The Agilis cards in the browser (Yamen 2026-11-30): the general board of every directorate for the national level
 * (balances, consumption, interventions, repairs, stops, the most and least consuming units and vehicles, a unit
 * opening its vehicles) and the cards of one directorate. Screenshots land in test-results/fuel-cards/.
 */
import { expect, test, type Page } from "@playwright/test";
import { makeSettings } from "../src/test/phase9Fixtures";
import { API, baseMock, commonAnswer, json, signIn } from "./phase7Helpers";

const SHOTS = "test-results/fuel-cards";
const T = "/api/v1/staff/tracking";

// ┏━━ SIMULATION [SIM] ━━ six directorates in November 2026, with amounts close to a directorate's yearly card (70 000 DT)
// ┃ PRODUCTION: GET /api/v1/staff/tracking/cards* answer from tracking.card_load, card_topup, card_number, the used
// ┃ vouchers, the missions, the Traccar readings, the maintenance card and tracking.stop.
// ┗━━━━━━━━━━━━━━━━
const GOVS = [
  { code: 11, name: "تونس", fr: "Tunis" },
  { code: 21, name: "نابل", fr: "Nabeul" },
  { code: 51, name: "سوسة", fr: "Sousse" },
  { code: 61, name: "صفاقس", fr: "Sfax" },
  { code: 71, name: "قفصة", fr: "Gafsa" },
  { code: 82, name: "مدنين", fr: "Médenine" },
];

interface Fig {
  vehicles: number;
  spent: number;
  interventions: number;
  repairs: number;
  oil: number;
  km: number;
  stops: number;
  open: number;
  balance: number;
  low?: number;
  negative?: number;
}
function totals(f: Fig) {
  const oil_cost = f.oil * 95;
  const maintenance_cost = f.repairs * 310;
  return {
    vehicles: f.vehicles,
    followed: f.vehicles,
    low: f.low ?? 0,
    negative: f.negative ?? 0,
    topups: Math.round(f.spent * 1.05),
    spent: f.spent,
    litres: Math.round(f.spent / 2.205),
    refuels: Math.round(f.spent / 140),
    cards_balance: f.balance,
    interventions: f.interventions,
    km_gps: Math.round(f.km * 0.8),
    km_written: f.km,
    km: f.km,
    stops: f.stops,
    stop_hours: Math.round(f.stops * 0.45 * 10) / 10,
    stops_open: f.open,
    repairs: f.repairs,
    oil_changes: f.oil,
    oil_cost,
    maintenance_cost,
    total_cost: f.spent + oil_cost + maintenance_cost,
    per_intervention: f.interventions ? Math.round((f.spent / f.interventions) * 1000) / 1000 : null,
    per_100km: f.km ? Math.round(((f.spent * 100) / f.km) * 1000) / 1000 : null,
  };
}
const main = (initial: number, spentSoFar: number, no: string) => ({
  card_no: no,
  opening: initial - spentSoFar,
  loads: 0,
  topups: Math.round(spentSoFar * 0.11),
  returns: 0,
  closing: initial - spentSoFar - Math.round(spentSoFar * 0.11),
});
const DIRS: [number, Fig, number, number][] = [
  [11, { vehicles: 64, spent: 9820, interventions: 412, repairs: 7, oil: 9, km: 31400, stops: 96, open: 18, balance: 2140, low: 3 }, 90000, 62000],
  [21, { vehicles: 38, spent: 5110, interventions: 198, repairs: 3, oil: 5, km: 18900, stops: 41, open: 6, balance: 1310 }, 60000, 41500],
  [51, { vehicles: 41, spent: 6045, interventions: 233, repairs: 5, oil: 4, km: 21250, stops: 55, open: 9, balance: 980, low: 2 }, 65000, 47800],
  [61, { vehicles: 52, spent: 7480, interventions: 301, repairs: 6, oil: 8, km: 26800, stops: 138, open: 41, balance: 1625, low: 4, negative: 1 }, 70000, 52100],
  [71, { vehicles: 27, spent: 3390, interventions: 121, repairs: 2, oil: 3, km: 14300, stops: 22, open: 2, balance: 760 }, 45000, 30600],
  [82, { vehicles: 33, spent: 4275, interventions: 156, repairs: 4, oil: 4, km: 19700, stops: 37, open: 5, balance: 1040, low: 1 }, 50000, 36900],
];
const DIRECTORATES = DIRS.map(([code, f, initial, spent], i) => ({
  gouvernorat_code: code,
  main: main(initial, spent, `7036 0000 ${String(1000 + i * 37)}`),
  ...totals(f),
}));
const unit = (id: string, name: string, gov: number, f: Fig) => ({ unit_id: id, unit_name: name, gouvernorat_code: gov, ...totals(f) });
const UNITS = [
  unit("u1", "وحدة تونس المدينة", 11, { vehicles: 14, spent: 2860, interventions: 121, repairs: 2, oil: 3, km: 8100, stops: 21, open: 4, balance: 410 }),
  unit("u2", "وحدة صفاقس المدينة", 61, { vehicles: 12, spent: 2140, interventions: 96, repairs: 2, oil: 2, km: 7300, stops: 38, open: 14, balance: 330, low: 2 }),
  unit("u3", "وحدة سوسة الشمالية", 51, { vehicles: 11, spent: 1905, interventions: 77, repairs: 1, oil: 1, km: 6400, stops: 17, open: 3, balance: 260 }),
  unit("u4", "وحدة بئر علي بن خليفة", 61, { vehicles: 8, spent: 1520, interventions: 44, repairs: 1, oil: 2, km: 6900, stops: 31, open: 11, balance: 140, low: 1 }),
  unit("u5", "وحدة نابل", 21, { vehicles: 10, spent: 1480, interventions: 61, repairs: 1, oil: 1, km: 5600, stops: 12, open: 1, balance: 300 }),
  unit("u6", "وحدة مدنين", 82, { vehicles: 9, spent: 1210, interventions: 48, repairs: 1, oil: 1, km: 5800, stops: 10, open: 2, balance: 290 }),
  unit("u7", "وحدة قفصة", 71, { vehicles: 8, spent: 1075, interventions: 39, repairs: 1, oil: 1, km: 4700, stops: 8, open: 1, balance: 250 }),
  unit("u8", "وحدة المحرس", 61, { vehicles: 6, spent: 690, interventions: 31, repairs: 0, oil: 1, km: 2600, stops: 12, open: 4, balance: 180 }),
  unit("u9", "وحدة قرقنة", 61, { vehicles: 4, spent: 310, interventions: 17, repairs: 0, oil: 0, km: 900, stops: 2, open: 0, balance: 220 }),
  unit("u10", "وحدة جربة ميدون", 82, { vehicles: 5, spent: 265, interventions: 14, repairs: 0, oil: 0, km: 1100, stops: 3, open: 0, balance: 195 }),
];
const vehicle = (id: string, code: string, label: string, u: string, uname: string, gov: number, spent: number, closing: number, inter: number, km: number, stops: number, state = "ok", repairs = 0) => ({
  id,
  card_no: `7036 2611 ${id.padStart(4, "0")}`,
  unit_id: u,
  topups: Math.round(spent * 1.1),
  code,
  label,
  kind: "fire_engine",
  unit_name: uname,
  gouvernorat_code: gov,
  fuel_type: "gasoil",
  spent,
  litres: Math.round(spent / 2.205),
  refuels: Math.round(spent / 140),
  closing,
  interventions: inter,
  state,
  km,
  stops,
  repairs,
  oil_changes: repairs ? 1 : 0,
  oil_cost: repairs ? 95 : 0,
  maintenance_cost: repairs * 310,
  per_intervention: inter ? Math.round((spent / inter) * 1000) / 1000 : null,
  per_100km: km ? Math.round(((spent * 100) / km) * 1000) / 1000 : null,
});
const VEHICLES = [
  vehicle("1", "51126", "شاحنة إطفاء كبيرة", "u2", "وحدة صفاقس المدينة", 61, 812, 38, 31, 2450, 14, "low", 1),
  vehicle("2", "40217", "شاحنة إطفاء", "u1", "وحدة تونس المدينة", 11, 765, 120, 35, 2210, 6),
  vehicle("3", "50761", "شاحنة إطفاء", "u4", "وحدة بئر علي بن خليفة", 61, 704, -22, 12, 3100, 20, "negative", 1),
  vehicle("4", "50726", "سيارة إسعاف", "u2", "وحدة صفاقس المدينة", 61, 512, 140, 41, 2380, 9),
  vehicle("5", "50678", "شاحنة إطفاء", "u8", "وحدة المحرس", 61, 401, 96, 18, 1520, 12),
  vehicle("6", "50795", "سيارة إسعاف", "u9", "وحدة قرقنة", 61, 182, 150, 11, 520, 2),
  vehicle("7", "82411", "سيارة إسعاف", "u10", "وحدة جربة ميدون", 82, 96, 140, 9, 430, 1),
  vehicle("8", "50805", "سيارة قيادة", "u2", "وحدة صفاقس المدينة", 61, 88, 152, 3, 610, 1),
  vehicle("9", "71102", "سيارة قيادة", "u7", "وحدة قفصة", 71, 71, 129, 2, 540, 0),
  vehicle("10", "50612", "شاحنة صهريج", "u4", "وحدة بئر علي بن خليفة", 61, 64, 86, 4, 260, 3),
];
const sum = (key: string) => DIRECTORATES.reduce((a, d) => a + ((d as unknown as Record<string, number | undefined>)[key] ?? 0), 0);
const NUMERIC = ["vehicles", "followed", "low", "negative", "topups", "spent", "litres", "refuels", "cards_balance", "interventions", "km_gps", "km_written", "km", "stops", "stop_hours", "stops_open", "repairs", "oil_changes", "oil_cost", "maintenance_cost", "total_cost"];
const TOTAL = {
  ...Object.fromEntries(NUMERIC.map((k) => [k, Math.round(sum(k) * 10) / 10])),
  per_intervention: Math.round((sum("spent") / sum("interventions")) * 1000) / 1000,
  per_100km: Math.round(((sum("spent") * 100) / sum("km")) * 1000) / 1000,
  main: Object.fromEntries(["opening", "loads", "topups", "returns", "closing"].map((k) => [k, DIRECTORATES.reduce((a, d) => a + ((d.main as unknown as Record<string, number | undefined>)[k] ?? 0), 0)])),
};
const used = [...VEHICLES].sort((a, b) => b.spent - a.spent);
const OVERVIEW = {
  start: "2026-11-01",
  end: "2026-11-30",
  kind: "month",
  total: TOTAL,
  directorates: DIRECTORATES,
  units: UNITS,
  stats: { units_most: UNITS.slice(0, 5), units_least: UNITS.slice(-5).reverse(), vehicles_most: used.slice(0, 5), vehicles_least: used.slice(-5).reverse(), idle_vehicles: 6 },
  vehicles: VEHICLES,
  months: [],
  low_dt: 50,
};

// The cards of Sfax (its main card and nine vehicles of its units).
const row = (v: (typeof VEHICLES)[number], opening: number, tracked = true) => ({
  id: v.id,
  card_no: v.card_no,
  code: v.code,
  label: v.label,
  kind: v.kind,
  unit_name: v.unit_name,
  fuel_type: v.fuel_type,
  tracked,
  followed: true,
  opening,
  topups: Math.round((v.closing + v.spent - opening) * 1000) / 1000,
  returns: 0,
  spent: v.spent,
  litres: v.litres,
  refuels: v.refuels,
  closing: v.closing,
  interventions: v.interventions,
  km_gps: tracked ? Math.round(v.km * 0.96) : null,
  km_written: v.km,
  state: v.state,
});
const SFAX_ROWS = VEHICLES.filter((v) => v.gouvernorat_code === 61).map((v, i) => row(v, [60, 110, 85, 140, 45, 70, 30][i] ?? 50, i !== 4));
const SFAX = DIRECTORATES.find((d) => d.gouvernorat_code === 61) ?? DIRECTORATES[0];
if (!SFAX) throw new Error("fixture");
const BOARD = {
  gouvernorat_code: 61,
  start: "2026-11-01",
  end: "2026-11-30",
  kind: "month",
  main: SFAX.main,
  rows: SFAX_ROWS,
  spent: SFAX.spent,
  litres: SFAX.litres,
  cards_balance: SFAX.cards_balance,
  interventions: SFAX.interventions,
  km_gps: SFAX.km_gps,
  km_written: SFAX.km_written,
  months: [],
  low_dt: 50,
};
const MOVES = [
  { id: "m1", kind: "topup", resource_id: "1", vehicle: "51126 · شاحنة إطفاء كبيرة", unit_name: "وحدة صفاقس المدينة", on_date: "2026-11-27", amount: 300, note: "تغذية أسبوعية", state: "active", cancel_reason: null, created_by_name: "رئيس مكتب المحروقات [SIM]", created_at: "2026-11-27T08:10:00Z" },
  { id: "m2", kind: "topup", resource_id: "3", vehicle: "50761 · شاحنة إطفاء", unit_name: "وحدة بئر علي بن خليفة", on_date: "2026-11-20", amount: 250, note: null, state: "active", cancel_reason: null, created_by_name: "رئيس مكتب المحروقات [SIM]", created_at: "2026-11-20T09:00:00Z" },
  { id: "m3", kind: "topup", resource_id: "4", vehicle: "50726 · سيارة إسعاف", unit_name: "وحدة صفاقس المدينة", on_date: "2026-11-14", amount: 400, note: null, state: "cancelled", cancel_reason: "خطأ في المبلغ", created_by_name: "رئيس مكتب المحروقات [SIM]", created_at: "2026-11-14T10:30:00Z" },
];

async function arabic(page: Page) {
  await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
}

async function mockApi(page: Page) {
  await baseMock(page);
  await page.route(`${API}/**`, async (route) => {
    const request = route.request();
    const { pathname } = new URL(request.url());
    const method = request.method();
    if (pathname === "/api/v1/geo/gouvernorats")
      return json(route, GOVS.map((g) => ({ code: g.code, iso_code: `TN-${g.code}`, name: g.name, name_ar: g.name, name_fr: g.fr, delegation_count: 10 })));
    if (pathname === "/api/v1/staff/settings") return json(route, { items: makeSettings(false), thresholds: [] });
    if (pathname === "/api/v1/staff/inventory/vehicles") return json(route, { items: [], can_edit: false, can_set_state: true, can_maintain: false });
    if (pathname === `${T}/settings`)
      return json(route, { fuel_types: [{ key: "gasoil", name: { ar: "غازوال", fr: "Gasoil" }, price: 2.205, active: true, builtin: true, sort: 10 }] });
    if (pathname === `${T}/cards/overview`) return json(route, OVERVIEW);
    if (pathname === `${T}/cards`) return json(route, BOARD);
    if (pathname === `${T}/cards/movements`) return json(route, MOVES);
    const common = commonAnswer(method, pathname, route);
    if (common) return common;
    return json(route, method === "GET" ? { items: [], next_cursor: null } : { detail: "not_found" }, method === "GET" ? 200 : 404);
  });
}

test.describe("Agilis cards", () => {
  test.use({ viewport: { width: 1360, height: 2600 } });
  test.beforeEach(async ({ page }) => {
    await mockApi(page);
  });

  test("the national board of every directorate, a unit opening its vehicles", async ({ page }) => {
    await signIn(page, ["ops_manager"], "مسؤول الإسناد [SIM]", { scope_level: "national" });
    await arabic(page);
    await page.goto("/fleet/tracking/cards");
    await expect(page.getByRole("heading", { name: "المتابعة العامة لبطاقات Agilis" })).toBeVisible();
    await expect(page.getByText("الوحدات الأكثر استهلاكًا")).toBeVisible();
    await page.getByRole("button", { name: "وحدة صفاقس المدينة" }).click();
    await expect(page.getByText("وسائل وحدة صفاقس المدينة")).toBeVisible();
    await page.setViewportSize({ width: 1360, height: await page.evaluate(() => document.documentElement.scrollHeight) });
    await page.screenshot({ path: `${SHOTS}/cards-1-national.png` });
  });

  test("the cards of one directorate", async ({ page }) => {
    await signIn(page, ["ops_manager"], "رئيس مكتب المحروقات [SIM]", { scope_level: "regional", gouvernorat_code: 61 });
    await arabic(page);
    await page.goto("/fleet/tracking/cards");
    await expect(page.getByRole("heading", { name: /البطاقة الأساسية/ })).toBeVisible();
    await expect(page.getByRole("heading", { name: /بطاقات الوسائل/ })).toBeVisible();
    await page.setViewportSize({ width: 1360, height: await page.evaluate(() => document.documentElement.scrollHeight) });
    await page.screenshot({ path: `${SHOTS}/cards-2-regional.png` });
  });
});
