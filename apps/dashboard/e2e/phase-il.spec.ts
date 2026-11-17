/**
 * IL1 in the browser (docs/phase-il/design-il.md): the analytics tabs «المواقع الفعلية» (the places coloured by kind,
 * the recurring places, a place's card and its proposal to the dangerous addresses) and «التعداد والمقارنة» (two
 * periods per kind and per gouvernorat), and the administrator's settings card. [SIM] data around Sfax. Screenshots for
 * the phase report land in test-results/phase-il/.
 */
import { expect, test, type Page } from "@playwright/test";
import type { SiteKind, SitePlace, SitesBoard, SitesCompare } from "../src/lib/incidentSites";
import { API, baseMock, commonAnswer, json, signIn } from "./phase7Helpers";

const SHOTS = "test-results/phase-il";
const S = "/api/v1/staff/analytics/sites";

const kind = (key: string, ar: string, colour: string, category: string, classification: string | null = null, extra: Partial<SiteKind> = {}): SiteKind => ({
  key,
  names: { ar, fr: ar, en: key },
  colour,
  category,
  classification,
  radius_m: null,
  suggest_aw: false,
  shown: true,
  ...extra,
});
const KINDS: SiteKind[] = [
  kind("forest_fire", "حريق غابات", "#C25E00", "fire", "forest_fire", { radius_m: 200 }),
  kind("home_fire", "حريق مسكن أو مبنى", "#D7141A", "fire", "residential_fire", { suggest_aw: true }),
  kind("road", "حادث مرور", "#7838A0", "traffic_accident", null, { suggest_aw: true }),
  kind("beach_rescue", "إنقاذ بالشواطئ", "#1976D2", "drowning", "beach"),
  kind("drowning", "غرق", "#00806A", "drowning"),
  kind("gas", "تسرب غاز", "#F5B400", "chemical_leak", "gas_leak", { suggest_aw: true }),
  kind("medical", "حالة صحية", "#188038", "medical"),
  kind("other", "تدخلات أخرى", "#3E4657", "*"),
];

let n = 0;
const place = (k: string, lat: number, lon: number, count: number, extra: Partial<SitePlace> = {}): SitePlace => ({
  key: `${k}:i-${++n}`,
  kind: k,
  lat,
  lon,
  count,
  approximate: false,
  recurring: count >= 3,
  first: "2026-08-21T09:10:00Z",
  last: "2026-11-14T17:40:00Z",
  units: ["مركز صفاقس المدينة"],
  gouvernorat_code: 61,
  suggest: count >= 3 && ["road", "home_fire", "gas"].includes(k),
  aw_marker_id: null,
  ...extra,
});
const PLACES: SitePlace[] = [
  place("road", 34.7712, 10.7375, 7, { units: ["مركز صفاقس الجنوبية", "مركز ساقية الزيت"] }),
  place("road", 34.7398, 10.7012, 4, { aw_marker_id: "m-1", suggest: false }),
  place("road", 34.8102, 10.6895, 3),
  place("home_fire", 34.7461, 10.7602, 3, { units: ["مركز صفاقس المدينة"] }),
  place("beach_rescue", 34.7231, 10.7899, 5, { units: ["مركز الشاطئ"] }),
  place("gas", 34.7559, 10.7488, 3),
  place("forest_fire", 34.9301, 10.4102, 2, { approximate: true, recurring: false, units: [] }),
  place("drowning", 34.6908, 10.8104, 1, { recurring: false }),
  place("medical", 34.7387, 10.7605, 2, { recurring: false }),
  place("medical", 34.7612, 10.7299, 1, { recurring: false }),
  place("other", 34.7802, 10.7701, 1, { recurring: false }),
  place("road", 34.6552, 10.6402, 1, { recurring: false, approximate: true }),
];
const BOARD: SitesBoard = {
  from: "2026-08-18",
  to: "2026-11-17",
  rules: { radius_m: 50, accuracy_max_m: 30, repeat: 3, repeat_months: 12 },
  kinds: KINDS,
  totals: { interventions: 33, places: PLACES.length, recurring: 6, approximate: 3 },
  by_kind: [
    { kind: "road", interventions: 15, places: 4, recurring: 3 },
    { kind: "home_fire", interventions: 3, places: 1, recurring: 1 },
    { kind: "beach_rescue", interventions: 5, places: 1, recurring: 1 },
    { kind: "gas", interventions: 3, places: 1, recurring: 1 },
    { kind: "forest_fire", interventions: 2, places: 1, recurring: 0 },
    { kind: "drowning", interventions: 1, places: 1, recurring: 0 },
    { kind: "medical", interventions: 3, places: 2, recurring: 0 },
    { kind: "other", interventions: 1, places: 1, recurring: 0 },
  ],
  places: PLACES,
};
const ROAD = PLACES[0] as SitePlace;
const CARD = {
  ...ROAD,
  events: [
    ["2026-11-14T17:40:00Z", "[SIM] اصطدام سيارتين، مفترق طريق المطار", "مركز صفاقس الجنوبية", "إسعاف 12", 6],
    ["2026-10-30T07:55:00Z", "[SIM] انقلاب دراجة نارية", "مركز ساقية الزيت", "إسعاف 7", 9],
    ["2026-10-11T21:05:00Z", "[SIM] اصطدام شاحنة بسيارة", "مركز صفاقس الجنوبية", "FPT-3", 14],
    ["2026-09-27T13:20:00Z", "[SIM] دهس مترجّل", "مركز صفاقس الجنوبية", "إسعاف 12", null],
  ].map(([at, title, unit, vehicle, acc], i) => ({
    incident_id: `i-r${i}`,
    at: at as string,
    title: title as string,
    unit: unit as string,
    vehicle: vehicle as string,
    accuracy_m: acc as number | null,
    approximate: acc === null,
    lat: 34.7712,
    lon: 10.7375,
  })),
};

const COMPARE: SitesCompare = {
  periods: [
    { from: "2024-05-01", to: "2025-05-03", days: 368, total: 1840 },
    { from: "2025-05-04", to: "2026-05-03", days: 365, total: 2015 },
  ],
  total: { counts: [1840, 2015], per_30_days: [150, 165.6], change_pct: [null, 9.5] },
  kinds: [
    ["road", 612, 702],
    ["home_fire", 184, 171],
    ["forest_fire", 96, 133],
    ["beach_rescue", 141, 158],
    ["drowning", 38, 31],
    ["gas", 57, 66],
    ["medical", 598, 631],
    ["other", 114, 123],
  ].map(([k, a, b]) => ({
    kind: k as string,
    counts: [a as number, b as number],
    per_30_days: [Math.round(((a as number) * 300) / 368) / 10, Math.round(((b as number) * 300) / 365) / 10],
    change_pct: [null, Math.round((((b as number) - (a as number)) / (a as number)) * 1000) / 10],
    share_pct: [Math.round(((a as number) / 1840) * 1000) / 10, Math.round(((b as number) / 2015) * 1000) / 10],
  })),
  gouvernorats: [
    [61, "صفاقس", 1102, 1214],
    [11, "تونس", 738, 801],
  ].map(([code, name, a, b]) => ({
    gouvernorat_code: code as number,
    name_ar: name as string,
    counts: [a as number, b as number],
    per_30_days: [0, 0],
    change_pct: [null, Math.round((((b as number) - (a as number)) / (a as number)) * 1000) / 10],
    share_pct: [Math.round(((a as number) / 1840) * 1000) / 10, Math.round(((b as number) / 2015) * 1000) / 10],
  })),
  kind_defs: KINDS,
};

async function mockApi(page: Page) {
  const m = await baseMock(page);
  await page.route(`${API}/**`, async (route) => {
    const request = route.request();
    const { pathname } = new URL(request.url());
    const method = request.method();
    // The national settings before the helpers' empty list: the administrator's card of IL1.
    if (pathname === "/api/v1/staff/settings") {
      return json(route, {
        items: [
          {
            key: "incident.sites",
            value: { radius_m: 50, accuracy_max_m: 30, repeat: 3, repeat_months: 12, kinds: KINDS },
            version: 1,
            updated_by_name: null,
            updated_at: null,
            editable: true,
          },
        ],
        thresholds: [],
      });
    }
    const common = commonAnswer(method, pathname, route);
    if (common) return common;
    if (pathname === S) return json(route, BOARD);
    if (pathname.startsWith(`${S}/places/`)) return json(route, CARD);
    if (pathname === `${S}/suggest`) return json(route, { marker_id: "m-9", status: "pending" }, 201);
    if (pathname === `${S}/compare`) return json(route, COMPARE);
    if (pathname === "/api/v1/staff/units") return json(route, []);
    // The ratings of the mobile app (settings page, phase P5b): none yet.
    if (pathname === "/api/v1/staff/app-feedback")
      return json(route, { days: 90, count: 0, average: null, by_stars: {}, by_build: [], remarks: [] });
    if (method === "GET") return json(route, { items: [], next_cursor: null });
    m.unexpected.push(`${method} ${pathname}`);
    return json(route, { detail: "not_found" }, 404);
  });
  return m;
}

test.describe("IL1: the actual incident locations and the general count", () => {
  test.use({ viewport: { width: 1440, height: 1400 } });

  test("the commander reads the places, opens a recurring one and proposes it", async ({ page }) => {
    await mockApi(page);
    await signIn(page, ["ops_manager"], "Hedi Manager");
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
    await page.goto("/analytics/sites?from=2026-08-18&to=2026-11-17");
    await expect(page.getByRole("link", { name: "المواقع الفعلية" })).toBeVisible();
    await expect(page.getByRole("heading", { name: /الأماكن المتكررة/ })).toBeVisible();
    await page.waitForTimeout(1500);
    await page.screenshot({ path: `${SHOTS}/il-1-board.png`, fullPage: true });

    await page.getByRole("button", { name: "بطاقة المكان" }).first().click();
    const card = page.locator(".sites-place");
    await expect(card.getByText("إسعاف 7")).toBeVisible();
    await card.getByLabel(/العنوان/).fill("مفترق طريق المطار، صفاقس الجنوبية");
    await card.getByRole("button", { name: "اقتراح على العناوين الخطرة" }).click();
    await expect(card.getByText("أُرسل الاقتراح")).toBeVisible();
    await card.scrollIntoViewIfNeeded();
    await card.screenshot({ path: `${SHOTS}/il-2-place-card.png` });
  });

  test("the count compares two periods per kind and per gouvernorat", async ({ page }) => {
    await mockApi(page);
    await signIn(page, ["central_committee"], "Nadia Central");
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
    await page.goto("/analytics/compare?p=2024-05-01..2025-05-03&p=2025-05-04..2026-05-03");
    await expect(page.getByRole("table", { name: "حسب نوع الحادث" })).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/il-3-compare.png`, fullPage: true });
  });

  test("the system administrator sets the radius and the kinds", async ({ page }) => {
    await mockApi(page);
    await page.setViewportSize({ width: 1440, height: 3200 });
    await signIn(page, ["sysadmin"], "Admin");
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
    await page.goto("/settings");
    const card = page.getByTestId("incident-sites-settings");
    await expect(card).toBeVisible();
    await page.locator("section.card", { has: card }).screenshot({ path: `${SHOTS}/il-4-settings.png` });
  });
});
