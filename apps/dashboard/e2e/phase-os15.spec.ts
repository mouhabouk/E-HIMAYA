/**
 * OS15 in the browser (docs/phase-os15/design-os15.md): the building damage cards of a crisis axis in its own tab and on
 * its map, the building file and the collapse warning, the coloured layer and the line of each card on the disasters
 * map, the line of the decision window, and no layer on the daily interactive map (Yamen 2026-11-16).
 * Screenshots for the phase report land in test-results/phase-os15/.
 */
import { expect, test, type Page } from "@playwright/test";
import type { BuildingColour, BuildingRow } from "../src/lib/buildings";
import { BUILDING_FILE, BUILDING_GRID, BUILDINGS_STATE, NABEUL_AXIS, NABEUL_DETAIL } from "../src/test/crisisData";
import { WINDOW_ACCESS_FULL, WINDOW_NOW } from "../src/test/windowData";
import { API, baseMock, commonAnswer, json, signIn } from "./phase7Helpers";

const SHOTS = "test-results/phase-os15";
const C = "/api/v1/staff/crisis";

// Forty buildings along the wadi of Nabeul, the worst near the bed (a simulation for the picture).
const SECTORS = ["حي النور", "حي الزيتون", "حي البحر", "المدينة العتيقة"];
const STREETS = ["نهج الحرية", "نهج الزيتون", "نهج البحر", "نهج القصبة", "نهج المنجي سليم"];
function rows(): BuildingRow[] {
  const out: BuildingRow[] = [];
  for (let i = 0; i < 40; i++) {
    const near = i % 5;
    const colour: BuildingColour = near === 0 ? "red" : near < 3 ? "yellow" : "green";
    out.push({
      id: `b${i + 1}`,
      number: i + 1,
      address: `${STREETS[i % 5]} ${10 + i}`,
      use: i === 7 ? "school" : i === 13 ? "health" : "home",
      sector: SECTORS[i % 3] ?? null,
      colour,
      habitable: colour === "green" || (colour === "yellow" && i % 2 === 0),
      dwellings: i === 7 || i === 13 ? 0 : 1 + (i % 4),
      cards: i % 6 === 0 ? 2 : 1,
      lat: 36.448 + (i % 8) * 0.0021 + (near === 0 ? 0.0004 : 0),
      lon: 10.728 + Math.floor(i / 8) * 0.0026,
      last_at: new Date(Date.now() - (40 - i) * 4 * 60_000).toISOString(),
      warning_id: i === 0 ? "w-1" : null,
    });
  }
  return out;
}
const BUILDINGS = rows();
const count = (c: BuildingColour) => BUILDINGS.filter((b) => b.colour === c).length;
const STATE = {
  ...BUILDINGS_STATE,
  axis: { ...BUILDINGS_STATE.axis, id: "ax-nabeul" },
  counts: { red: count("red"), yellow: count("yellow"), green: count("green") },
  cards: 47,
  out_dwellings: 31,
  people_out: 127,
  shelter_free: 85,
  shelter_gap: 42,
  buildings: BUILDINGS,
  sectors: [
    { name: "حي النور", estimated: 60, done: 14, red: 3, yellow: 6, green: 5 },
    { name: "حي الزيتون", estimated: 30, done: 13, red: 3, yellow: 5, green: 5 },
    { name: "حي البحر", estimated: 25, done: 13, red: 2, yellow: 5, green: 6 },
    { name: "المدينة العتيقة", estimated: 45, done: 0, red: 0, yellow: 0, green: 0 },
  ],
  sensitive: [
    { number: 8, use: "school", address: "نهج القصبة 17", colour: "yellow" as const },
    { number: 14, use: "health", address: "نهج البحر 23", colour: "red" as const },
  ],
  estimate: {
    covered: true,
    expected_buildings: 160,
    seen_buildings: 40,
    red: { low: 21, high: 38 },
    yellow: { low: 46, high: 71 },
    people_out: { low: 390, high: 650 },
    sectors_without_estimate: [],
  },
  priorities: [
    { sector: "المدينة العتيقة", rank: 1, left: 45, damage_rate: 0.64, expected_red: 9.6, sensitive: 1, reason: "not_visited:45" },
    { sector: "حي النور", rank: 2, left: 46, damage_rate: 0.63, expected_red: 11.5, sensitive: 0, reason: "left:46:of:60:red:3" },
    { sector: "حي الزيتون", rank: 3, left: 17, damage_rate: 0.6, expected_red: 4.3, sensitive: 0, reason: "left:17:of:30:red:3" },
    { sector: "حي البحر", rank: 4, left: 12, damage_rate: 0.53, expected_red: 2.5, sensitive: 0, reason: "left:12:of:25:red:2" },
  ],
  flags: [
    { kind: "sensitive_open" as const, buildings: [8, 14], detail: "2" },
    { kind: "near_other" as const, buildings: [21, 22], detail: "نهج الزيتون 31 / نهج البحر 32" },
    { kind: "lighter_often" as const, buildings: [3, 9], detail: "منير الحاج:2:6" },
  ],
  brief:
    "المباني (AX-2026-014): قيّمت الفرق 40 مبنى في 3 أحياء (8 أحمر، 16 أصفر، 16 أخضر). في الساعة الأخيرة: +2 أحمر، +3 أصفر، +4 أخضر. حوالي 127 شخصا دون مبيت، والأماكن الشاغرة في الإيواء 85، أي عجز بحوالي 42. مدرسة نهج القصبة 17: أصفر. مؤسسة صحية نهج البحر 23: أحمر. التقدّم الأضعف: المدينة العتيقة (0 من 45).",
};
const FILE = {
  ...BUILDING_FILE,
  building: { ...BUILDINGS[0], warning_id: null },
  history: [
    { ...BUILDING_FILE.history[0], client_id: "c0", colour: "yellow" as const, suggested: "yellow" as const, because: ["water_line"], seen: ["water_line"], device_at: new Date(Date.now() - 3 * 3600_000).toISOString(), restriction: "الطابق العلوي فقط", photos: [] },
    { ...BUILDING_FILE.history[0], client_id: "c1", device_at: new Date(Date.now() - 50 * 60_000).toISOString() },
  ],
};
const MAP = [
  {
    axis: STATE.axis,
    counts: STATE.counts,
    people_out: STATE.people_out,
    shelter_gap: STATE.shelter_gap,
    points: BUILDINGS.map((b) => ({ id: b.id, number: b.number, lat: b.lat, lon: b.lon, colour: b.colour, use: b.use, address: b.address })),
  },
];
const NOW = {
  ...WINDOW_NOW,
  axes: [
    {
      ...WINDOW_NOW.axes[0],
      id: "ax-nabeul",
      exposure: null,
      buildings: { ...STATE.counts, people_out: STATE.people_out, at: new Date(Date.now() - 6 * 60_000).toISOString() },
    },
  ],
};
const NABEUL = { code: 21, iso_code: "TN-21", name: "نابل", name_ar: "نابل", name_fr: "Nabeul", delegation_count: 16 };

async function mockApi(page: Page) {
  const m = await baseMock(page);
  const asked: string[] = [];
  await page.route(`${API}/**`, async (route) => {
    const request = route.request();
    const { pathname } = new URL(request.url());
    const method = request.method();
    asked.push(`${method} ${pathname}`);
    if (pathname === "/api/v1/geo/gouvernorats") return json(route, [NABEUL]);
    if (pathname === "/api/v1/staff/window/access") return json(route, WINDOW_ACCESS_FULL);
    const common = commonAnswer(method, pathname, route);
    if (common) return common;
    if (pathname === `${C}/boundaries`) return json(route, { type: "FeatureCollection", features: [] });
    if (pathname === `${C}/axes`) return json(route, { items: [NABEUL_AXIS] });
    if (pathname === `${C}/axes/ax-nabeul`) return json(route, NABEUL_DETAIL);
    if (pathname === `${C}/axes/ax-nabeul/exposure`) return json(route, { estimate: null, default_ring_m: 1000, rings: [0, 1000], can_compute: true, has_area: true });
    if (pathname === `${C}/axes/ax-nabeul/buildings`) return json(route, STATE);
    if (pathname === `${C}/axes/ax-nabeul/buildings/1`) return json(route, FILE);
    if (pathname === `${C}/axes/ax-nabeul/buildings/1/warning`) return json(route, { building: 1, warning_id: "w-1" });
    if (pathname === `${C}/buildings/grid/flood`) return json(route, BUILDING_GRID);
    if (pathname === `${C}/buildings/map`) return json(route, { items: MAP });
    if (pathname === `${C}/disasters/map`)
      return json(route, {
        figures: NABEUL_AXIS.figures,
        areas: [{ id: NABEUL_AXIS.id, level: NABEUL_AXIS.level, area: NABEUL_AXIS.area }],
        incidents: NABEUL_DETAIL.incidents,
        shelters: NABEUL_DETAIL.shelters,
        evacuations: NABEUL_DETAIL.evacuations,
      });
    if (pathname === "/api/v1/staff/window/now") return json(route, NOW);
    if (method === "GET") return json(route, { items: [], next_cursor: null });
    m.unexpected.push(`${method} ${pathname}`);
    return json(route, { detail: "not_found" }, 404);
  });
  return { ...m, asked };
}

const ROOM = { scope_level: "regional", gouvernorat_code: 21 };

test.describe("OS15: damaged buildings of a crisis axis", () => {
  test.use({ viewport: { width: 1440, height: 1300 } });

  test.beforeEach(async ({ page }) => {
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
  });

  test("the room reads the cards, opens a building and confirms the warning", async ({ page }) => {
    const m = await mockApi(page);
    await signIn(page, ["ops_manager"], "Sami Operator", ROOM);
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
    await page.goto("/axes/ax-nabeul?tab=buildings");
    await expect(page.getByText("إلى أين بعد ذلك")).toBeVisible();
    await page.locator(".ops-bottom__body").evaluate((el) => {
      el.style.height = "auto";
      el.style.overflow = "visible";
    });
    await page.locator(".ops-room").evaluate((el) => {
      el.style.overflow = "visible";
      el.style.height = "auto";
    });
    await page.locator(".bld").scrollIntoViewIfNeeded();
    await page.waitForTimeout(800);
    await page.locator(".bld").screenshot({ path: `${SHOTS}/os15-axis-tab.png` });
    const axisMap = page.locator(".maplibregl-map").first();
    await axisMap.scrollIntoViewIfNeeded();
    await page.waitForTimeout(1200);
    await axisMap.screenshot({ path: `${SHOTS}/os15-axis-map.png` });

    await page.getByRole("button", { name: "B-001" }).click();
    const file = page.locator(".bld-file");
    await expect(file.getByText("تجويف تحت الأساس أو انجراف التربة حوله")).toBeVisible();
    await file.screenshot({ path: `${SHOTS}/os15-building-file.png` });
    const posted = page.waitForRequest((r) => r.method() === "POST" && r.url().endsWith("/axes/ax-nabeul/buildings/1/warning"));
    await file.getByRole("button", { name: "تأكيد تحذير «مبنى آيل للسقوط»" }).click();
    await posted;
    expect(m.unexpected).toEqual([]);
  });

  test("the disasters map colours the buildings and each card counts them", async ({ page }) => {
    await mockApi(page);
    await signIn(page, ["ops_manager"], "Sami Operator", ROOM);
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
    await page.goto("/disasters");
    const line = page.locator(".disaster-card__buildings");
    await expect(line).toBeVisible();
    await expect(line.getByRole("link")).toHaveAttribute("href", "/axes/ax-nabeul?tab=buildings");
    await expect(page.getByRole("button", { name: /المباني المتضررة/ })).toBeVisible();
    await page.waitForTimeout(1500);
    await page.locator(".disasters-layout").screenshot({ path: `${SHOTS}/os15-disasters-map.png` });
  });

  test("the decision window shows the colours under the axis", async ({ page }) => {
    await mockApi(page);
    await signIn(page, ["ops_manager"], "Sami Operator", ROOM);
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
    await page.goto("/window");
    const line = page.locator(".win-axis__exposure").filter({ hasText: "المباني المقيّمة" });
    await expect(line).toBeVisible();
    await expect(line.getByRole("link")).toHaveAttribute("href", "/axes/ax-nabeul?tab=buildings");
    await page.locator(".win-axis").first().screenshot({ path: `${SHOTS}/os15-window.png` });
  });

  test("the daily interactive map has no buildings layer", async ({ page }) => {
    const m = await mockApi(page);
    await signIn(page, ["ops_manager"], "Sami Operator", ROOM);
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
    await page.goto("/map");
    await page.waitForTimeout(1500);
    await expect(page.getByLabel("المباني المتضررة")).toHaveCount(0);
    expect(m.asked.filter((a) => a.includes("/buildings"))).toEqual([]);
  });
});
