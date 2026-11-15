/**
 * OS13 in the browser (docs/phase-os13/design-os13.md): the daily fire readiness level of the forest zones, as a tab of
 * the weather suggestions, an optional layer of the interactive map and a card of the decision window; and the system
 * administrator who hides the whole idea. Screenshots for the phase report land in test-results/phase-os13/.
 */
import { readFileSync } from "node:fs";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { WINDOW_ACCESS_FULL, WINDOW_NOW } from "../src/test/windowData";
import { API, baseMock, commonAnswer, json, signIn } from "./phase7Helpers";

const SHOTS = "test-results/phase-os13";
const R = "/api/v1/staff/fire-readiness";
const JENDOUBA = 32;

interface SimZone {
  delegation_id: number;
  gouvernorat_code: number;
  name: { ar: string; fr: string; en: string };
  forest_km2: number;
  forest_areas: number;
  label: [number, number];
  geometry: unknown;
  levels: number[];
  fwi: number[];
  rank: number[];
}
const SIM = JSON.parse(readFileSync(new URL("./fixtures/os13-zones-sim.json", import.meta.url), "utf8")) as { zones: SimZone[] };
const SETTINGS = JSON.parse(readFileSync(new URL("./fixtures/os13-settings-sim.json", import.meta.url), "utf8")) as {
  actions: Record<string, unknown>;
};
const today = new Date().toISOString().slice(0, 10);
const now = new Date().toISOString();

const zoneOut = (z: SimZone) => ({
  delegation_id: z.delegation_id,
  name: z.name,
  forest_km2: z.forest_km2,
  levels: z.levels,
  fwi: z.fwi,
  rank: z.rank,
  why: ["percentile", "percentile", "percentile"],
  percentiles: { "50": 12.1, "75": 19.8, "90": 28.4, "97": 37.9 },
  history_simulated: true,
  decided: null,
});

function proposal(code: number, over: Record<string, unknown> = {}) {
  const zones = SIM.zones.filter((z) => z.gouvernorat_code === code);
  const levels = [0, 1, 2].map((d) => Math.max(...zones.map((z) => z.levels[d] ?? 1)));
  return {
    id: `p-${code}`,
    gouvernorat_code: code,
    day: today,
    computed_at: now,
    levels,
    status: "pending",
    zones: zones.map(zoneOut),
    decided_levels: null,
    reason: null,
    decided_by_name: null,
    decided_at: null,
    reminded_at: null,
    schedule_items: 0,
    simulated: true,
    can_decide: true,
    axis_suggested: zones.filter((z) => z.levels[0] === 5).length >= 2,
    earlier: [],
    ...over,
  };
}

function overview(codes: number[]) {
  return {
    day: today,
    in_season: true,
    actions: SETTINGS.actions,
    actions_simulated: true,
    compute_after: "06:30",
    remind_at: "09:00",
    proposals: codes.map((c) => proposal(c, c === JENDOUBA ? {} : { status: "accepted", decided_by_name: "رئيس القاعة", decided_at: now, schedule_items: 5, can_decide: false })),
    climate_points: 61,
    climate_simulated: true,
  };
}

function layer(offset: number) {
  return {
    type: "FeatureCollection",
    day: today,
    simulated: true,
    features: SIM.zones.map((z) => ({
      type: "Feature",
      id: z.delegation_id,
      geometry: z.geometry,
      properties: {
        delegation_id: z.delegation_id,
        gouvernorat_code: z.gouvernorat_code,
        name: z.name,
        forest_km2: z.forest_km2,
        level: z.levels[offset],
        computed: z.levels[offset],
        fwi: z.fwi[offset],
        rank: z.rank[offset],
        why: "percentile",
        status: offset === 0 ? "pending" : null,
        proposal_id: `p-${z.gouvernorat_code}`,
        label: z.label,
      },
    })),
  };
}

const GOUVERNORATS = [
  { code: 32, iso_code: "TN-32", name: "جندوبة", name_ar: "جندوبة", name_fr: "Jendouba", delegation_count: 9 },
  { code: 33, iso_code: "TN-33", name: "الكاف", name_ar: "الكاف", name_fr: "Le Kef", delegation_count: 11 },
  { code: 31, iso_code: "TN-31", name: "باجة", name_ar: "باجة", name_fr: "Béja", delegation_count: 9 },
  { code: 23, iso_code: "TN-23", name: "بنزرت", name_ar: "بنزرت", name_fr: "Bizerte", delegation_count: 14 },
];

async function mockApi(page: Page, opts: { hidden?: string[]; codes?: number[] } = {}) {
  const m = await baseMock(page);
  const decided: unknown[] = [];
  await page.route(`${API}/**`, async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const { pathname } = url;
    const method = request.method();
    if (pathname === "/api/v1/geo/gouvernorats") return json(route, GOUVERNORATS);
    if (pathname === "/api/v1/staff/features/mine") return json(route, { granted: [], hidden: opts.hidden ?? [], lent: {} });
    if (pathname === "/api/v1/staff/window/access") return json(route, WINDOW_ACCESS_FULL);
    if (pathname === "/api/v1/staff/window/now") return json(route, { ...WINDOW_NOW, axes: [] });
    const common = commonAnswer(method, pathname, route);
    if (common) return common;
    if (pathname === R) return json(route, overview(opts.codes ?? [JENDOUBA]));
    if (pathname === `${R}/zones`) return json(route, layer(Number(url.searchParams.get("offset") ?? 0)));
    if (pathname === `${R}/p-${JENDOUBA}/decide` && method === "POST") {
      decided.push(request.postDataJSON());
      return json(route, { proposal: proposal(JENDOUBA, { status: "accepted", can_decide: false }), schedule: "added", schedule_items: 6, cancelled_items: 0 });
    }
    if (method === "GET") return json(route, { items: [], next_cursor: null });
    m.unexpected.push(`${method} ${pathname}`);
    return json(route, { detail: "not_found" }, 404);
  });
  return { ...m, decided };
}

const ROOM = { scope_level: "regional", gouvernorat_code: JENDOUBA };

test.describe("OS13: the daily fire readiness level", () => {
  test.use({ viewport: { width: 1440, height: 1300 } });

  test.beforeEach(async ({ page }) => {
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
  });

  test("the room head reads the proposal of Jendouba and accepts it", async ({ page }) => {
    const m = await mockApi(page);
    await signIn(page, ["ops_manager"], "Sami Operator", ROOM);
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
    await page.goto("/weather/suggestions/readiness");
    await expect(page.getByRole("link", { name: "عين دراهم" })).toBeVisible();
    await expect(page.getByText(/يُقترح فتح محور أزمة/)).toBeVisible();
    await expect(page.getByRole("link", { name: "مستوى التأهب للحرائق" })).toHaveAttribute("aria-current", "page");
    await page.waitForTimeout(600);
    await page.screenshot({ path: `${SHOTS}/os13-page.png`, fullPage: true });
    // Accessibility (WCAG 2.2 AA): no serious or critical violation on the page, in the light theme.
    const axe = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
    expect(axe.violations.filter((v) => v.impact === "serious" || v.impact === "critical").map((v) => v.id)).toEqual([]);
    await page.getByRole("button", { name: "تعديل" }).click();
    await page.locator(".ready-decide").screenshot({ path: `${SHOTS}/os13-edit.png` });
    await page.getByRole("button", { name: "إلغاء" }).click();
    await page.getByRole("button", { name: "قبول" }).click();
    await expect(page.getByText("سُجّل القرار.")).toBeVisible();
    expect(m.decided).toEqual([{ decision: "accept" }]);
    expect(m.unexpected).toEqual([]);
  });

  test("the forest zones are an optional layer of the interactive map, for three days", async ({ page }) => {
    await mockApi(page);
    await signIn(page, ["central_committee"], "Central Room");
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
    await page.goto("/map?layers=readiness");
    await expect(page.getByRole("checkbox", { name: "مستوى التأهب للحرائق" })).toBeChecked();
    await expect(page.getByRole("link", { name: "المصدر: مستوى التأهب للحرائق" })).toHaveAttribute("href", "/weather/suggestions/readiness");
    await expect(page.getByText(/38 منطقة غابية/)).toBeVisible();
    await page.waitForTimeout(2500);
    await page.screenshot({ path: `${SHOTS}/os13-map-panel.png` });
    const map = page.locator(".maplibregl-map").first();
    await map.scrollIntoViewIfNeeded();
    await page.waitForTimeout(1500);
    await map.screenshot({ path: `${SHOTS}/os13-map.png` });
  });

  test("the decision window shows the level of each gouvernorat", async ({ page }) => {
    await mockApi(page, { codes: [JENDOUBA, 33, 31, 23] });
    await signIn(page, ["central_committee"], "Central Room");
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
    await page.goto("/window");
    const card = page.locator("section", { has: page.getByRole("heading", { name: "مستوى التأهب للحرائق اليوم" }) });
    await expect(card).toBeVisible();
    await expect(card.getByRole("link", { name: "فتح مستوى التأهب" })).toHaveAttribute("href", "/weather/suggestions/readiness");
    await card.screenshot({ path: `${SHOTS}/os13-window.png` });
  });

  test("hidden by the system administrator, the tab, the layer and the card disappear", async ({ page }) => {
    await mockApi(page, { hidden: ["fire_readiness"] });
    await signIn(page, ["ops_manager"], "Sami Operator", ROOM);
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
    await page.goto("/weather/suggestions");
    await expect(page.getByRole("heading", { name: "تنبيهات جوية مقترحة" })).toBeVisible();
    await expect(page.getByRole("link", { name: "مستوى التأهب للحرائق" })).toHaveCount(0);
    await page.goto("/map");
    await expect(page.getByRole("checkbox", { name: "مستوى التأهب للحرائق" })).toHaveCount(0);
    await page.goto("/weather/suggestions/readiness");
    await expect(page.getByRole("link", { name: "عين دراهم" })).toHaveCount(0);
  });
});
