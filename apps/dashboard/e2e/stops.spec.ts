/**
 * Stops outside the stations in the browser (Yamen 2026-11-30, additions/gasoil-app, mockup 42-gasoil/05): the tab of
 * the trackers page with its summary per vehicle, the stops to verify and their review, the excluded sites and the
 * thresholds; the optional layer of the interactive map; the alert of the decision window. Screenshots land in
 * test-results/stops/.
 */
import { expect, test, type Page } from "@playwright/test";
import { makeSettings } from "../src/test/phase9Fixtures";
import { WINDOW_ACCESS_FULL, WINDOW_NOW } from "../src/test/windowData";
import { API, baseMock, commonAnswer, json, signIn } from "./phase7Helpers";

const SHOTS = "test-results/stops";
const T = "/api/v1/staff/tracking";
const ROOM = { scope_level: "regional", gouvernorat_code: 61 };

// ┏━━ SIMULATION ━━ the tracked vehicles of Sfax in November 2026, figures of the Sfax fuel workbook (additions/gasoil-app)
// ┃ PRODUCTION: GET /api/v1/staff/tracking/stops* answer from tracking.stop, found once a day from the Traccar paths.
// ┗━━━━━━━━━━━━━━━━
const vehicle = (id: string, code: string, label: string, unit: string) => ({ id, code, label, kind: "fire_engine", unit_name: unit, gouvernorat_code: 61 });
const V = [
  vehicle("1", "50761", "إطفاء بئر علي", "وحدة بئر علي بن خليفة"),
  vehicle("2", "51126", "إطفاء صفاقس", "وحدة صفاقس المدينة"),
  vehicle("3", "50678", "إطفاء المحرس", "وحدة المحرس"),
  vehicle("4", "50795", "إسعاف قرقنة", "وحدة قرقنة"),
  vehicle("5", "50726", "إسعاف صفاقس", "وحدة صفاقس المدينة"),
];
const summaryRow = (i: number, stops: number, hours: number, open: number, recorded: number, interventions: number, tone: string) => ({
  ...V[i],
  stops,
  hours,
  open,
  recorded,
  reviewed: stops - open - recorded,
  interventions,
  ratio: interventions ? Math.round((stops / interventions) * 10) / 10 : null,
  tone,
});
const SUMMARY = {
  rows: [
    summaryRow(0, 20, 6.1, 14, 1, 1, "red"),
    summaryRow(1, 20, 7.4, 9, 5, 5, "red"),
    summaryRow(2, 12, 5.2, 4, 2, 2, "red"),
    summaryRow(3, 6, 2.3, 0, 5, 5, "green"),
    summaryRow(4, 9, 3.8, 0, 7, 7, "green"),
  ],
  tracked: 12,
  vehicles: 41,
  stops: 138,
  hours: 61,
  open: 41,
  interventions: 74,
  ratio: 1.9,
  median_minutes: 16,
  sites: 13,
};
// The Sfax app's monthly synthesis of 50678 (El Mahres), from the video of 2026-11-30: GPS stops / declared interventions.
const MONTHS = ["01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11"].map((m) => `2026-${m}-01`);
const PAIRS: [number, number, number][] = [[6, 5, 2.5], [6, 3, 2.2], [3, 3, 1.6], [3, 3, 1.6], [9, 4, 7], [29, 9, 12], [24, 8, 19], [22, 7, 9], [12, 2, 3], [10, 3, 8], [8, 3, 7]];
const cell = ([stops, interventions, hours]: [number, number, number]) => ({
  stops,
  hours,
  avg_minutes: Math.round((hours * 60) / stops),
  long: 0,
  long_hours: 0,
  interventions,
  gap: stops - interventions,
  ratio: Math.round((stops / interventions) * 10) / 10,
});
const MONTHLY = {
  months: MONTHS,
  rows: MONTHS.map((month, k) => ({ ...V[2], month, ...cell(PAIRS[k] as [number, number, number]) })),
  totals: MONTHS.map((month, k) => ({ month, ...cell(PAIRS[k] as [number, number, number]) })),
};
const HOTSPOTS = [
  { lat: 34.7472, lon: 10.7395, stops: 14, vehicles: 3, hours: 4.2, open: 9, first_at: "2026-11-02T07:10:00Z", last_at: "2026-11-27T15:40:00Z", gouvernorat_code: 61, reason: "refuel", radius_m: 180 },
  { lat: 34.5251, lon: 10.4993, stops: 6, vehicles: 1, hours: 2.9, open: 6, first_at: "2026-11-05T09:00:00Z", last_at: "2026-11-25T11:20:00Z", gouvernorat_code: 61, reason: null, radius_m: 150 },
];
const stop = (id: string, i: number, start: string, end: string, minutes: number, extra: Record<string, unknown> = {}) => ({
  ...V[i],
  id,
  resource_id: V[i]?.id,
  started_at: start,
  ended_at: end,
  minutes,
  lat: 34.62 + Number(id.slice(1)) * 0.03,
  lon: 10.42 + Number(id.slice(1)) * 0.04,
  site_m: 3800 + Number(id.slice(1)) * 700,
  klass: minutes > 240 ? "long" : "probable",
  state: "open",
  incident_id: null,
  nearby_incident_id: null,
  incident_category: null,
  incident_opened_at: null,
  reason: null,
  note: null,
  reviewed_by_name: null,
  reviewed_at: null,
  ...extra,
});
const STOPS = [
  stop("s1", 0, "2026-11-12T14:40:00Z", "2026-11-12T15:25:00Z", 45, { nearby_incident_id: "i-9", incident_category: "fire", incident_opened_at: "2026-11-12T14:20:00Z" }),
  stop("s2", 1, "2026-11-12T09:05:00Z", "2026-11-12T14:30:00Z", 325),
  stop("s3", 2, "2026-11-11T17:10:00Z", "2026-11-11T17:38:00Z", 28),
  stop("s4", 4, "2026-11-10T10:00:00Z", "2026-11-10T10:52:00Z", 52, { state: "recorded", incident_id: "i-4", incident_category: "traffic_accident", incident_opened_at: "2026-11-10T09:48:00Z" }),
  stop("s5", 3, "2026-11-09T12:00:00Z", "2026-11-09T12:40:00Z", 40, { state: "not_intervention", reason: "refuel", note: "محطة الطريق 1", reviewed_by_name: "رئيس القاعة الجهوية", reviewed_at: "2026-11-10T08:00:00Z" }),
];
const SITES = [
  { id: "x1", gouvernorat_code: 61, name: "الورشة الجهوية بصفاقس", kind: "workshop", lat: 34.765, lon: 10.73, radius_m: 300, note: null, state: "active", created_by_name: "إدارة الصيانة", updated_by_name: null, updated_at: "2026-11-01T08:00:00Z" },
  { id: "x2", gouvernorat_code: 61, name: "المركز المتقدم بشاطئ الشفار", kind: "advanced_post", lat: 34.55, lon: 10.55, radius_m: null, note: "صيفي", state: "active", created_by_name: "رئيس القاعة الجهوية", updated_by_name: null, updated_at: "2026-11-01T08:00:00Z" },
];
const SETTINGS = { stop_min_minutes: 5, stop_radius_m: 150, stop_site_m: 500, stop_long_hours: 4, stop_alert_minutes: 15, stops_scanned_on: "2026-11-29", updated_by_name: "مدير النظام" };
const CANDIDATES = [{ id: "i-9", category: "fire", status: "closed", opened_at: "2026-11-12T14:20:00Z", distance_m: 120 }];
const NOW = {
  ...WINDOW_NOW,
  stops: {
    total: 3,
    min_minutes: 15,
    days: 7,
    items: [
      { id: "s1", resource_id: "1", code: "50761", label: "إطفاء بئر علي", gouvernorat_code: 61, started_at: "2026-11-28T14:40:00Z", ended_at: "2026-11-28T15:25:00Z", minutes: 45, lat: 34.65, lon: 10.46, nearby: true },
      { id: "s3", resource_id: "3", code: "50678", label: "إطفاء المحرس", gouvernorat_code: 61, started_at: "2026-11-27T17:10:00Z", ended_at: "2026-11-27T17:38:00Z", minutes: 28, lat: 34.71, lon: 10.54, nearby: false },
      { id: "s6", resource_id: "2", code: "51126", label: "إطفاء صفاقس", gouvernorat_code: 61, started_at: "2026-11-26T09:05:00Z", ended_at: "2026-11-26T10:10:00Z", minutes: 65, lat: 34.8, lon: 10.7, nearby: false },
    ],
  },
};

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
    if (pathname === "/api/v1/staff/inventory/vehicles") return json(route, { items: [], can_edit: false, can_set_state: true, can_maintain: false });
    if (pathname === `${T}/stops/summary`) return json(route, SUMMARY);
    if (pathname === `${T}/stops/monthly`) return json(route, MONTHLY);
    if (pathname === `${T}/stops/hotspots`) return json(route, HOTSPOTS);
    if (pathname === `${T}/stops`) {
      const state = new URL(request.url()).searchParams.get("state");
      return json(route, state ? STOPS.filter((s) => s.state === state) : STOPS);
    }
    if (pathname === `${T}/stops/layer`) return json(route, { stops: STOPS.filter((s) => s.state === "open"), sites: SITES });
    if (pathname === `${T}/stops/s1/candidates`) return json(route, CANDIDATES);
    if (pathname === `${T}/stop-sites`) return json(route, SITES);
    if (pathname === `${T}/stops/settings`) return json(route, SETTINGS);
    if (pathname === "/api/v1/staff/window/access") return json(route, WINDOW_ACCESS_FULL);
    if (pathname === "/api/v1/staff/window/now") return json(route, NOW);
    const common = commonAnswer(method, pathname, route);
    if (common) return common;
    return json(route, method === "GET" ? { items: [], next_cursor: null } : { detail: "not_found" }, method === "GET" ? 200 : 404);
  });
}

test.describe("Stops outside the stations", () => {
  test.use({ viewport: { width: 1280, height: 2300 } });
  test.beforeEach(async ({ page }) => {
    await mockApi(page);
  });

  test("a directorate sets its stops against the recorded interventions and reviews one", async ({ page }) => {
    await signIn(page, ["ops_manager"], "رئيس القاعة الجهوية", ROOM);
    await arabic(page);
    await page.goto("/fleet/tracking/stops");
    await expect(page.getByRole("link", { name: "التوقفات خارج الثكنات" })).toBeVisible();
    const first = page.getByRole("row", { name: /50761/ }).first();
    await expect(first).toContainText("للتحقق (أكثر من المسجّل)");
    await expect(page.getByRole("row", { name: /50795/ }).first()).toContainText("متطابق");
    await expect(page.getByText(/لا يُحتسب أي توقف تدخلا/)).toBeVisible();
    await page.getByRole("combobox", { name: "الحالة" }).selectOption("");
    await expect(page.getByRole("heading", { name: "التوقفات (5)" })).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/stops-1-tab.png` });

    await page.getByRole("row", { name: /50761/ }).last().getByRole("button", { name: "تحقق" }).click();
    const dialog = page.getByRole("dialog", { name: /التحقق من توقف/ });
    await expect(dialog).toContainText("120 م");
    await dialog.screenshot({ path: `${SHOTS}/stops-2-review.png` });
  });

  test("the months of a vehicle, its GPS stops against the recorded interventions, and a detected site", async ({ page }) => {
    await signIn(page, ["ops_manager"], "رئيس القاعة الجهوية", ROOM);
    await arabic(page);
    await page.goto("/fleet/tracking/stops");
    const monthly = page.getByRole("region", { name: "التوقفات والتدخلات المسجّلة حسب الشهر" });
    await expect(monthly.getByRole("figure", { name: "توقفات GPS مقابل التدخلات المسجّلة" })).toBeVisible();
    await expect(monthly).toContainText("132 توقف GPS مقابل 50 تدخلًا مسجّلًا");
    await expect(page.locator(".kpi").filter({ hasText: "المدة الوسيطة للتوقف" })).toBeVisible();
    await monthly.screenshot({ path: `${SHOTS}/stops-7-monthly.png` });
    const spots = page.getByRole("region", { name: /المواقع المكتشفة/ });
    await spots.getByRole("row", { name: /34\.7472/ }).getByRole("button", { name: "استثناء هذا الموقع" }).click();
    await expect(page.getByRole("dialog", { name: "إضافة موقع مستثنى" })).toBeVisible();
    await spots.screenshot({ path: `${SHOTS}/stops-8-hotspots.png` });
  });

  test("the system administrator sets the thresholds and the excluded sites", async ({ page }) => {
    await signIn(page, ["sysadmin"], "مدير النظام");
    await arabic(page);
    await page.goto("/fleet/tracking/stops");
    const settings = page.getByRole("region", { name: /عتبات التوقفات/ });
    await expect(settings).toBeVisible();
    await page.getByRole("region", { name: /المواقع المستثناة/ }).screenshot({ path: `${SHOTS}/stops-3-sites.png` });
    await settings.screenshot({ path: `${SHOTS}/stops-4-settings.png` });
  });

  test("the decision window asks to verify the possible unrecorded interventions", async ({ page }) => {
    await signIn(page, ["ops_manager"], "رئيس القاعة الجهوية", ROOM);
    await arabic(page);
    await page.goto("/window");
    const card = page.locator(".win-stops");
    await expect(card).toContainText("تدخل غير مسجّل محتمل (3)");
    await card.screenshot({ path: `${SHOTS}/stops-5-window.png` });
  });

  test("the interactive map draws the optional layer", async ({ page }) => {
    await signIn(page, ["ops_manager"], "رئيس القاعة الجهوية", ROOM);
    await arabic(page);
    await page.goto("/map?layers=stops");
    const asked = page.waitForRequest((r) => r.url().includes(`${T}/stops/layer`));
    await asked;
    await page.waitForTimeout(2500);
    const map = page.locator(".maplibregl-map").first();
    await map.scrollIntoViewIfNeeded();
    await page.waitForTimeout(2500);
    await page.screenshot({ path: `${SHOTS}/stops-6-map.png` });
  });
});
