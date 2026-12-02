/**
 * OS6 in the browser (docs/phase-os6/design-os6.md): the consumables on the vehicles and their expiry inside the fleet
 * (the column «المحتوى», the panel of a vehicle, the tab «المستهلكات» with the restock requests, the expiring lots, the
 * general inventory by unit for analytical accounting and the standard kit), and the live coverage that counts the
 * ready vehicles short of their kit. Screenshots for the phase report land in test-results/phase-os6/.
 */
import { expect, test, type Page } from "@playwright/test";
import { makeSettings } from "../src/test/phase9Fixtures";
import { API, baseMock, commonAnswer, json, signIn } from "./phase7Helpers";

const SHOTS = "test-results/phase-os6";

// ┏━━ SIMULATION ━━ a gouvernorat with three units, its fire engines and ambulances, their lots and a month of missions
// ┃ PRODUCTION: GET /api/v1/staff/consumables/* answer from inv.kit_* and the mission records (odometer, consumables).
// ┗━━━━━━━━━━━━━━━━
const names = (ar: string, fr: string, en: string) => ({ ar, fr, en });
const ITEMS = [
  { key: "foam", name: names("رغوة AFFF", "Mousse AFFF", "AFFF foam"), unit: names("جركان 20 ل", "bidon 20 l", "20 l jerrycan"), expires: true, record_key: "foam_l", per_unit: 20, simulated: true },
  { key: "powder_ext", name: names("مطفأة بودرة 9 كغ", "Extincteur poudre 9 kg", "9 kg powder extinguisher"), unit: names("مطفأة", "extincteur", "extinguisher"), expires: true, record_key: "powder_kg", per_unit: 9, simulated: true },
  { key: "ba_cylinder", name: names("قارورة تنفس", "Bouteille ARI", "BA cylinder"), unit: names("قارورة", "bouteille", "cylinder"), expires: true, record_key: null, per_unit: 1, simulated: true },
  { key: "first_aid_bag", name: names("حقيبة إسعافات أولية", "Sac de premiers secours", "First aid bag"), unit: names("حقيبة", "sac", "bag"), expires: true, record_key: null, per_unit: 1, simulated: true },
  { key: "oxygen", name: names("قارورة أكسجين 5 ل", "Bouteille d'oxygène 5 l", "5 l oxygen bottle"), unit: names("قارورة", "bouteille", "bottle"), expires: true, record_key: "oxygen_l", per_unit: 1000, simulated: true },
  { key: "saline", name: names("محلول ملحي 500 مل", "Sérum physiologique", "Saline 500 ml"), unit: names("كيس", "poche", "bag"), expires: true, record_key: null, per_unit: 1, simulated: true },
];
const STANDARDS = [
  {
    category_key: "fire_engine",
    simulated: true,
    rows: [
      { item_key: "foam", min_qty: 4, full_qty: 6, essential: true },
      { item_key: "powder_ext", min_qty: 1, full_qty: 2, essential: false },
      { item_key: "ba_cylinder", min_qty: 4, full_qty: 4, essential: true },
      { item_key: "first_aid_bag", min_qty: 1, full_qty: 1, essential: false },
    ],
  },
  {
    category_key: "ambulance",
    simulated: true,
    rows: [
      { item_key: "oxygen", min_qty: 2, full_qty: 3, essential: true },
      { item_key: "saline", min_qty: 6, full_qty: 10, essential: false },
      { item_key: "first_aid_bag", min_qty: 1, full_qty: 1, essential: true },
    ],
  },
];

function vehicle(id: string, label: string, kind: string, category: string, unit = "وحدة صفاقس المدينة") {
  return {
    id,
    unit_id: "u-1",
    unit_name: unit,
    gouvernorat_code: 61,
    category_key: category,
    kind,
    label,
    code: `SF-${id}`,
    specs: {},
    state: "ready",
    year: 2020,
    notes: null,
    plate: `${150 + Number(id) * 7} تونس ${4100 + Number(id) * 131}`,
    odometer_km: 61000 + Number(id) * 8200,
    version: 1,
    updated_at: "2026-11-15T07:00:00Z",
  };
}
const VEHICLES = [
  vehicle("1", "إطفاء 1", "fire_engine", "fire_engine"),
  vehicle("2", "إطفاء 2", "fire_engine", "fire_engine", "وحدة عقارب"),
  vehicle("3", "إسعاف 1", "ambulance", "ambulance"),
  vehicle("4", "إسعاف 2", "ambulance", "ambulance", "وحدة جبنيانة"),
];
const STATES = [
  { vehicle_id: "1", state: "essential_short", short: 1, expiring: 1, families: ["fire"], ready: true },
  { vehicle_id: "2", state: "complete", short: 0, expiring: 0, families: ["fire"], ready: true },
  { vehicle_id: "3", state: "short", short: 1, expiring: 0, families: ["medical", "road"], ready: true },
  { vehicle_id: "4", state: "complete", short: 0, expiring: 1, families: ["medical", "road"], ready: true },
];
const lot = (id: string, qty: number, batch: string, expires_on: string, days: number) => ({
  id,
  qty,
  batch,
  expires_on,
  expired: days < 0,
  days,
});
const KIT = {
  vehicle_id: "1",
  label: "إطفاء 1",
  category_key: "fire_engine",
  state: "essential_short",
  items: [
    { item_key: "foam", min_qty: 4, full_qty: 6, essential: true, qty: 2, expired: 0, state: "short", next_expiry: "2027-02-10", lots: [lot("l-1", 2, "AF-2611", "2027-02-10", 87)] },
    { item_key: "powder_ext", min_qty: 1, full_qty: 2, essential: false, qty: 2, expired: 0, state: "expiring", next_expiry: "2026-12-02", lots: [lot("l-2", 1, "PX-1102", "2026-12-02", 17), lot("l-3", 1, "PX-1309", "2027-09-01", 290)] },
    { item_key: "ba_cylinder", min_qty: 4, full_qty: 4, essential: true, qty: 4, expired: 0, state: "ok", next_expiry: "2028-05-01", lots: [lot("l-4", 4, "BA-77", "2028-05-01", 533)] },
    { item_key: "first_aid_bag", min_qty: 1, full_qty: 1, essential: false, qty: 1, expired: 0, state: "ok", next_expiry: "2027-06-30", lots: [lot("l-5", 1, "FA-12", "2027-06-30", 227)] },
  ],
  events: [
    { id: "e-1", kind: "consumed", item_key: "foam", qty: -3, gap: 0, batch: null, expires_on: null, assignment_id: "a-1", incident_category: "fire", reason: null, details: {}, created_by_name: "قائد الفريق", created_at: "2026-11-14T16:20:00Z" },
    { id: "e-2", kind: "checked", item_key: null, qty: 0, gap: 0, batch: null, expires_on: null, assignment_id: null, incident_category: null, reason: "مطابق", details: {}, created_by_name: "قائد الفريق", created_at: "2026-11-15T06:05:00Z" },
    { id: "e-3", kind: "restocked", item_key: "foam", qty: 1, gap: 0, batch: "AF-2611", expires_on: "2027-02-10", assignment_id: null, incident_category: null, reason: null, details: {}, created_by_name: "مخزن الإدارة الجهوية", created_at: "2026-11-13T10:00:00Z" },
  ],
  request: {
    id: "r-1",
    vehicle_id: "1",
    vehicle_label: "إطفاء 1",
    unit_name: "وحدة صفاقس المدينة",
    gouvernorat_code: 61,
    items: { foam: 4 },
    essential: true,
    sources: [],
    opened_at: "2026-11-14T16:20:00Z",
  },
  can_manage: true,
  warn_days: 30,
};
const OVERVIEW = {
  vehicles: 4,
  complete: 2,
  short: 1,
  essential_short: 1,
  expiring_lots: 2,
  expiring: [
    { lot_id: "l-2", vehicle_id: "1", vehicle_label: "إطفاء 1", unit_name: "وحدة صفاقس المدينة", item_key: "powder_ext", qty: 1, batch: "PX-1102", expires_on: "2026-12-02", days: 17 },
    { lot_id: "l-9", vehicle_id: "4", vehicle_label: "إسعاف 2", unit_name: "وحدة جبنيانة", item_key: "saline", qty: 4, batch: "SL-55", expires_on: "2026-12-10", days: 25 },
  ],
  requests: [
    KIT.request,
    { id: "r-2", vehicle_id: "3", vehicle_label: "إسعاف 1", unit_name: "وحدة صفاقس المدينة", gouvernorat_code: 61, items: { saline: 6 }, essential: false, sources: [], opened_at: "2026-11-15T09:40:00Z" },
  ],
  usage: [
    { incident_category: "fire", item_key: "foam", qty: 7 },
    { incident_category: "fire", item_key: "powder_ext", qty: 2 },
    { incident_category: "traffic_accident", item_key: "first_aid_bag", qty: 3 },
    { incident_category: "medical", item_key: "saline", qty: 11 },
  ],
  month: "2026-11",
  warn_days: 30,
  can_manage: true,
};
const ACCOUNTING = {
  month: "2026-11",
  missions: 41,
  distance_km: 1386,
  without_odometer: 3,
  units: [
    { unit_id: "u-1", unit_name: "وحدة صفاقس المدينة", gouvernorat_code: 61, vehicles: 3, missions: 22, distance_km: 611, without_odometer: 1, record: { water_m3: 48, foam_l: 140, fuel_l: 310 }, kit_used: { foam: 7, saline: 9 }, kit_restocked: { foam: 4 }, kit_gap: {} },
    { unit_id: "u-2", unit_name: "وحدة عقارب", gouvernorat_code: 61, vehicles: 2, missions: 11, distance_km: 498, without_odometer: 2, record: { water_m3: 31, fuel_l: 205 }, kit_used: { powder_ext: 2, first_aid_bag: 1 }, kit_restocked: {}, kit_gap: {} },
    { unit_id: "u-3", unit_name: "وحدة جبنيانة", gouvernorat_code: 61, vehicles: 1, missions: 8, distance_km: 277, without_odometer: 0, record: { oxygen_l: 2400, fuel_l: 96 }, kit_used: { saline: 2, first_aid_bag: 2 }, kit_restocked: { saline: 4 }, kit_gap: {} },
  ],
};
const CATALOGUE = [
  { key: "fire_engine", kind: "vehicle", family: "fire", name: names("شاحنة إطفاء", "Fourgon incendie", "Fire engine"), specs: [], levels: 1, active: true },
  { key: "ambulance", kind: "vehicle", family: "medical", name: names("سيارة إسعاف", "Ambulance", "Ambulance"), specs: [], levels: 1, active: true },
];

async function mockApi(page: Page) {
  await baseMock(page);
  await page.route(`${API}/**`, async (route) => {
    const request = route.request();
    const { pathname } = new URL(request.url());
    const method = request.method();
    const C = "/api/v1/staff/consumables";
    if (pathname === "/api/v1/staff/settings") return json(route, { items: makeSettings(false), thresholds: [] });
    if (pathname === "/api/v1/staff/inventory/vehicles")
      return json(route, { items: VEHICLES, can_edit: true, can_set_state: true, can_maintain: true });
    if (pathname === "/api/v1/staff/inventory/vehicle-events") return json(route, { items: [] });
    if (pathname === "/api/v1/staff/inventory/catalogue") return json(route, { items: CATALOGUE, can_manage: false });
    if (pathname === `${C}/items`) return json(route, { items: ITEMS, standards: STANDARDS, warn_days: 30, can_edit_standard: true });
    if (pathname === `${C}/vehicles`) return json(route, { items: STATES });
    if (pathname === `${C}/vehicles/1`) return json(route, KIT);
    if (pathname === `${C}/overview`) return json(route, OVERVIEW);
    if (pathname === `${C}/accounting`) return json(route, ACCOUNTING);
    if (pathname === `${C}/prices`) return json(route, { rows: [], fuel_price: 2.205, fuels: [{ key: "gasoil", name: { ar: "غازوال" }, price: 2.205, active: true }], can_edit: false });
    const common = commonAnswer(method, pathname, route);
    if (common) return common;
    return json(route, method === "GET" ? { items: [], next_cursor: null } : { detail: "not_found" }, method === "GET" ? 200 : 404);
  });
}

test.describe("OS6: consumables and expiry on the vehicles", () => {
  test.use({ viewport: { width: 1280, height: 1700 } });
  test.beforeEach(async ({ page }) => {
    await mockApi(page);
  });

  test("the fleet shows each vehicle's kit and opens its contents and expiry", async ({ page }) => {
    await signIn(page, ["maintenance_officer"], "إدارة الصيانة", { scope_level: "regional", gouvernorat_code: 61 });
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
    await page.goto("/fleet");
    await expect(page.getByText(/بنقص في المحتوى/)).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/os6-1-dashboard.png` });
    await page.goto("/fleet/vehicles");
    const row = page.getByRole("row", { name: /إطفاء 1/ });
    await expect(row).toContainText("نقص أساسي");
    await page.screenshot({ path: `${SHOTS}/os6-2-vehicles.png` });
    await row.getByRole("button", { name: "المحتوى" }).click();
    await expect(page.getByRole("dialog", { name: /المحتوى والصلاحية: إطفاء 1/ })).toBeVisible();
    await expect(page.getByText("PX-1102")).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/os6-3-panel.png` });
    await page.getByRole("button", { name: "تسجيل دفعة" }).click();
    await expect(page.getByLabel("رقم الدفعة")).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/os6-4-lot.png` });
  });

  test("the tab of the fleet: requests, expiry, the general inventory and the standard kit", async ({ page }) => {
    await signIn(page, ["ops_manager"], "رئيس القاعة الجهوية", { scope_level: "regional", gouvernorat_code: 61 });
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
    await page.goto("/fleet/consumables");
    await expect(page.getByRole("heading", { name: "طلبات التزويد المفتوحة" })).toBeVisible();
    await expect(page.getByText("PX-1102")).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/os6-5-consumables.png`, fullPage: true });
    const inventory = page.getByRole("region", { name: /الجرد العام للاستهلاك/ });
    await expect(inventory).toContainText("1.386");
    await inventory.scrollIntoViewIfNeeded();
    await page.screenshot({ path: `${SHOTS}/os6-6-accounting.png` });
    await page.getByRole("heading", { name: "العدّة النموذجية لكل نوع مركبة" }).scrollIntoViewIfNeeded();
    await page.screenshot({ path: `${SHOTS}/os6-7-standard.png` });
  });
});
