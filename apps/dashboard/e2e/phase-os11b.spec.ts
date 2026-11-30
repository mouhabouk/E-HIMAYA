/**
 * OS11 package B in the browser (docs/phase-os11/design-os11.md §8): the odometer and its correction, the oil changes and
 * their reminders, the fuel vouchers and the refuels, the consumption against the norms and the cost of each vehicle,
 * five tabs of the fleet. Screenshots for the phase report land in test-results/phase-os11b/.
 */
import { expect, test, type Page } from "@playwright/test";
import { makeSettings } from "../src/test/phase9Fixtures";
import { API, baseMock, commonAnswer, json, signIn } from "./phase7Helpers";

const SHOTS = "test-results/phase-os11b";
const T = "/api/v1/staff/tracking";

// ┏━━ SIMULATION ━━ the vehicles of Sfax, their odometers, oil changes, vouchers and costs over a month
// ┃ PRODUCTION: GET /api/v1/staff/tracking/* answer from tracking.odo_day, oil_change, voucher and the OS3 records.
// ┗━━━━━━━━━━━━━━━━
const V1 = { id: "1", label: "إطفاء 1", code: "61-210", kind: "fire_engine", unit_name: "وحدة صفاقس المدينة", tracked: true, corrected: true };
const V2 = { id: "2", label: "إطفاء 2", code: "61-214", kind: "fire_engine", unit_name: "وحدة عقارب", tracked: true, corrected: false };
const V3 = { id: "3", label: "إسعاف 1", code: "61-305", kind: "ambulance", unit_name: "وحدة صفاقس المدينة", tracked: false, corrected: false };
const V4 = { id: "4", label: "إسعاف 2", code: "61-309", kind: "ambulance", unit_name: "وحدة جبنيانة", tracked: true, corrected: false };
const V = [V1, V2, V3, V4];
const base = (v: typeof V1) => ({ ...v, gouvernorat_code: 61 });
const BOARD = V.map((v, i) => ({
  ...base(v),
  positioning: v.tracked ? "gps" : "phone",
  location: { lat: 34.74 + i * 0.02, lon: 10.76 },
  location_at: "2026-11-19T07:40:00Z",
  location_source: v.tracked ? "tracker" : "phone",
  odometer_start: 84_200 + i * 9_000,
  odometer_end: 86_150 + i * 9_000 + i * 120,
  km: 1950 + i * 120,
  km_day: Math.round(((1950 + i * 120) / 30) * 10) / 10,
}));
const FIXES = [
  { id: "f1", resource_id: "1", label: "إطفاء 1", code: "61-210", kind: "fire_engine", gouvernorat_code: 61, read_at: "2026-11-12T08:00:00Z", tracker_km: 85_640, offset_km: 60, correct_km: 85_700, reason: "قراءة لوحة القيادة يوم الفحص الدوري", created_by_name: "مدير النظام", created_at: "2026-11-12T08:05:00Z" },
];
const OIL = [
  { ...base(V2), profile: "truck", odometer_km: 95_270, plan_km: 10_000, registered: true, last_on: "2026-05-02", last_km: 85_170, since_km: 10_100, left_km: -100, days_left: 0, state: "over", next_reminder_km: null, over_since: "2026-11-17", central: false, read_on: null, reading_old: false, location: null },
  { ...base(V4), profile: "car", odometer_km: 113_510, plan_km: 8000, registered: true, last_on: "2026-07-20", last_km: 105_960, since_km: 7550, left_km: 450, days_left: 7, state: "due", next_reminder_km: 400, over_since: null, central: false, read_on: null, reading_old: false, location: null },
  { ...base(V1), profile: "truck", odometer_km: 86_150, plan_km: 10_000, registered: true, last_on: "2026-09-01", last_km: 80_100, since_km: 6050, left_km: 3950, days_left: 61, state: "ok", next_reminder_km: null, over_since: null, central: false, read_on: null, reading_old: false, location: null },
  { ...base(V3), profile: "car", odometer_km: 104_390, plan_km: 8000, registered: false, last_on: null, last_km: null, since_km: null, left_km: null, days_left: null, state: "unregistered", next_reminder_km: null, over_since: null, central: false, read_on: "2026-10-02", reading_old: true, location: null },
];
const SUMMARY = [
  { gouvernorat_code: 61, vehicles: 4, over: 1, soon: 1, unregistered: 1, car_l: 7, truck_l: 22, central: 0 },
  { gouvernorat_code: 32, vehicles: 6, over: 2, soon: 0, unregistered: 3, car_l: 0, truck_l: 44, central: 1 },
];
const voucher = (n: number, v: typeof V1, state: string, extra: Record<string, unknown> = {}) => ({
  ...base(v), id: `vo-${n}`, number: `J-2026-${String(n).padStart(4, "0")}`, resource_id: v.id, litres: v.kind === "ambulance" ? 40 : 120,
  fuel_type: v.kind === "ambulance" ? "unleaded" : "gasoil",
  issued_on: "2026-11-15", issued_by_name: "رئيس القاعة الجهوية", state, used_on: null, litres_given: null, odometer_km: null,
  cost: null, station: null, used_by_name: null, cancel_reason: null, ...extra,
});
const VOUCHERS = [
  voucher(31, V1, "issued", { issued_on: "2026-11-19" }),
  voucher(27, V4, "late", { issued_on: "2026-11-08" }),
  voucher(24, V2, "used", { used_on: "2026-11-14", litres_given: 118, odometer_km: 94_880, cost: 260.19, station: "عقارب" }),
  voucher(19, V3, "cancelled", { cancel_reason: "الوسيلة في الورشة" }),
];
const FUEL = {
  rows: [
    { ...base(V2), vouchers: 3, litres: 352, km: 820, l100: 42.9, norm: 38, deviation_pct: 13, cost: 776.16, fuel_type: "gasoil" },
    { ...base(V1), vouchers: 4, litres: 610, km: 1950, l100: 31.3, norm: 38, deviation_pct: -18, cost: 1345.05, fuel_type: "gasoil" },
    { ...base(V4), vouchers: 2, litres: 120, km: 610, l100: 19.7, norm: 14, deviation_pct: 41, cost: 264.6, fuel_type: "unleaded" },
  ],
  anomalies: [
    { level: "red", kind: "over_norm", resource_id: "4", label: "إسعاف 2", code: "61-309", l100: 19.7, norm: 14, deviation_pct: 41 },
    { level: "amber", kind: "late_voucher", resource_id: "4", label: "إسعاف 2", code: "61-309", number: "J-2026-0027", on: "2026-11-08", days: 11 },
    { level: "amber", kind: "no_move", resource_id: "2", label: "إطفاء 2", code: "61-214", number: "J-2026-0024", on: "2026-11-14", litres: 118 },
  ],
  litres: 1082,
  cost: 2385.81,
  price: 2.205,
  fuels: [
    { fuel_type: "gasoil", price: 2.205, litres: 962, cost: 2121.21 },
    { fuel_type: "unleaded", price: 2.525, litres: 120, cost: 264.6 },
  ],
};
const COSTS = {
  start: "2026-10-21",
  end: "2026-11-19",
  cmp_start: "2026-09-21",
  cmp_end: "2026-10-20",
  rows: [
    { ...base(V2), fuel: 776.16, oil: 0, maintenance: 640, parts: 1180, total: 2596.16, km: 820, per_km: 3.166, previous: 1210.4, change_pct: 114, interventions: 4, missions: 5, consumables: {}, repairs: 1, spare_parts: [] },
    { ...base(V1), fuel: 1345.05, oil: 180, maintenance: 0, parts: 0, total: 1525.05, km: 1950, per_km: 0.782, previous: 1490.2, change_pct: 2, interventions: 9, missions: 11, consumables: {}, repairs: 0, spare_parts: [] },
    { ...base(V4), fuel: 264.6, oil: 95, maintenance: 120, parts: 60, total: 539.6, km: 610, per_km: 0.885, previous: 610.3, change_pct: -12, interventions: 3, missions: 3, consumables: {}, repairs: 1, spare_parts: [] },
  ],
  totals: { fuel: 2385.81, oil: 275, maintenance: 760, parts: 1240, total: 4660.81, previous: 3310.9, km: 3380, per_km: 1.379, interventions: 15, missions: 19, repairs: 2 },
};
const SETTINGS = {
  oil_default_km: 10_000, oil_first_km: 500, oil_step_km: 100, oil_car_l: 7, oil_truck_l: 22, fuel_price: 2.205,
  voucher_late_days: 7, reading_days: 30, central_over_days: 7, gap_pct: 20, coverage_pct: 90, updated_by_name: null,
  fuel_types: [
    { key: "gasoil", name: { ar: "غازوال", fr: "Gasoil", en: "Diesel" }, price: 2.205, sort: 10, active: true, builtin: true },
    { key: "gasoil_50", name: { ar: "غازوال 50", fr: "Gasoil 50", en: "Diesel 50 ppm" }, price: 2.565, sort: 20, active: true, builtin: false },
    { key: "unleaded", name: { ar: "بنزين خالٍ من الرصاص", fr: "Essence sans plomb", en: "Unleaded petrol" }, price: 2.525, sort: 30, active: true, builtin: false },
  ],
  rules: [
    { kind: "ambulance", oil_km: 8000, fuel_l100: 14, tank_l: 80, fuel_type: "unleaded" },
    { kind: "command_vehicle", oil_km: 10_000, fuel_l100: 10, tank_l: 70 },
    { kind: "fire_engine", oil_km: 10_000, fuel_l100: 38, tank_l: 150 },
    { kind: "rescue_vehicle", oil_km: 10_000, fuel_l100: 30, tank_l: 150 },
    { kind: "water_tanker", oil_km: 10_000, fuel_l100: 42, tank_l: 150 },
  ],
};
const FLEET = V.map((v, i) => ({
  ...base(v), unit_id: `u-${i}`, category_key: v.kind, specs: {}, state: "ready", year: 2020, notes: null,
  plate: `${150 + i * 7} تونس ${4100 + i * 131}`, odometer_km: BOARD[i]?.odometer_end ?? null, version: 1, updated_at: "2026-11-15T07:00:00Z",
}));

async function arabic(page: Page) {
  await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
}

async function mockApi(page: Page) {
  await baseMock(page);
  await page.route(`${API}/**`, async (route) => {
    const request = route.request();
    const { pathname } = new URL(request.url());
    const method = request.method();
    if (pathname === "/api/v1/staff/settings") return json(route, { items: makeSettings(false), thresholds: [] });
    if (pathname === "/api/v1/staff/inventory/vehicles") return json(route, { items: FLEET, can_edit: true, can_set_state: true, can_maintain: true });
    if (pathname === `${T}/odometer`) return json(route, BOARD);
    if (pathname === `${T}/odometer/fixes`) return json(route, FIXES);
    if (pathname === `${T}/oil`) return json(route, OIL);
    if (pathname === `${T}/oil/summary`) return json(route, SUMMARY);
    if (pathname === `${T}/vehicles/2/oil`) return json(route, [{ id: "c-1", resource_id: "2", done_on: "2026-05-02", odometer_km: 85_170, plan_km: 10_000, grade: "15W-40", litres: 22, cost: 180, note: null, created_by_name: "رئيس مركز عقارب", created_at: "2026-05-02T09:00:00Z" }]);
    if (pathname === `${T}/vouchers`) return json(route, VOUCHERS);
    if (pathname === `${T}/fuel`) return json(route, FUEL);
    if (pathname === `${T}/costs`) return json(route, COSTS);
    if (pathname === `${T}/settings`) return json(route, SETTINGS);
    const common = commonAnswer(method, pathname, route);
    if (common) return common;
    return json(route, method === "GET" ? { items: [], next_cursor: null } : { detail: "not_found" }, method === "GET" ? 200 : 404);
  });
}

test.describe("OS11 package B: odometer, oil, fuel vouchers and costs", () => {
  test.use({ viewport: { width: 1280, height: 1500 } });
  test.beforeEach(async ({ page }) => {
    await mockApi(page);
  });

  test("a directorate follows its odometers, oil, vouchers, fuel and costs", async ({ page }) => {
    await signIn(page, ["ops_manager"], "رئيس القاعة الجهوية", { scope_level: "regional", gouvernorat_code: 61 });
    await arabic(page);
    await page.goto("/fleet/tracking/odometer");
    const first = page.getByRole("row", { name: /61-210/ }).first();
    await expect(first).toContainText("مصحّح");
    // The correction is the system administrator's: the room does not see the button.
    await expect(first.getByRole("button", { name: "تصحيح العدّاد" })).toHaveCount(0);
    await page.screenshot({ path: `${SHOTS}/os11b-1-odometer.png` });

    await page.goto("/fleet/tracking/oil");
    await expect(page.getByRole("row", { name: /61-214/ })).toContainText("تجاوز العتبة");
    await expect(page.getByRole("row", { name: /61-309/ })).toContainText("التذكير القادم عند 400 كم");
    await page.screenshot({ path: `${SHOTS}/os11b-2-oil.png` });
    await page.getByRole("row", { name: /61-214/ }).getByRole("button", { name: "تسجيل تغيير" }).click();
    await expect(page.getByRole("dialog", { name: /تغيير زيت 61-214/ })).toBeVisible();
    await page.getByRole("dialog").screenshot({ path: `${SHOTS}/os11b-3-oil-form.png` });

    await page.goto("/fleet/tracking/vouchers");
    await expect(page.getByRole("row", { name: /J-2026-0027/ })).toContainText("متأخرة");
    await expect(page.getByRole("row", { name: /J-2026-0024/ }).getByRole("button", { name: "تسجيل التزوّد" })).toHaveCount(0);
    await page.screenshot({ path: `${SHOTS}/os11b-4-vouchers.png` });
    await page.getByRole("row", { name: /J-2026-0031/ }).getByRole("button", { name: "تسجيل التزوّد" }).click();
    await expect(page.getByRole("dialog", { name: /J-2026-0031/ })).toBeVisible();
    await page.getByRole("dialog").screenshot({ path: `${SHOTS}/os11b-5-refuel.png` });

    await page.goto("/fleet/tracking/fuel");
    await expect(page.getByText("تجاوز المعيار")).toBeVisible();
    // Each fuel with its price (Yamen 2026-11-30): gasoil, petrol for the ambulances.
    await expect(page.getByRole("row", { name: /61-309/ })).toContainText("بنزين خالٍ من الرصاص");
    await page.screenshot({ path: `${SHOTS}/os11b-6-fuel.png` });

    await page.goto("/fleet/tracking/costs");
    await expect(page.getByRole("row", { name: /61-214/ })).toContainText("+114");
    await page.screenshot({ path: `${SHOTS}/os11b-7-costs.png` });
  });

  test("the system administrator corrects an odometer; the maintenance department sets the plans", async ({ page }) => {
    await signIn(page, ["sysadmin"], "مدير النظام");
    await arabic(page);
    await page.goto("/fleet/tracking/odometer");
    await page.getByRole("row", { name: /61-210/ }).first().getByRole("button", { name: "تصحيح العدّاد" }).click();
    const dialog = page.getByRole("dialog", { name: /تصحيح عدّاد 61-210/ });
    await expect(dialog).toBeVisible();
    await dialog.getByLabel(/السبب/).fill("قراءة لوحة القيادة يوم الفحص الدوري");
    await dialog.screenshot({ path: `${SHOTS}/os11b-8-odo-fix.png` });

    await signIn(page, ["maintenance_officer"], "إدارة الصيانة");
    await arabic(page);
    await page.goto("/fleet/tracking/oil");
    await expect(page.getByText("متابعة الزيوت حسب الإدارة")).toBeVisible();
    await expect(page.getByText("إعدادات الأسطول: عتبات الزيت ومعايير الوقود وسعره والآجال")).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/os11b-9-oil-national.png` });
    const fuels = page.getByRole("region", { name: "أنواع الوقود وسعر اللتر" });
    await expect(fuels.getByRole("row", { name: /غازوال 50/ })).toBeVisible();
    await expect(fuels.getByRole("checkbox").first()).toBeDisabled();
    await page.getByRole("region", { name: /إعدادات الأسطول/ }).screenshot({ path: `${SHOTS}/os11b-10-settings.png` });
  });
});
