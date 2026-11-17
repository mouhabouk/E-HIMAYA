/**
 * OS23 in the browser (docs/phase-os23/design-os23.md): the GloFAS river discharge forecast and the SPI drought index,
 * as a tab of the weather suggestions with a window per river point, two optional layers of the interactive map, and
 * the system administrator who hides the whole idea. Screenshots for the phase report land in test-results/phase-os23/.
 */
import { readFileSync } from "node:fs";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { WINDOW_ACCESS_FULL, WINDOW_NOW } from "../src/test/windowData";
import { API, baseMock, commonAnswer, json, signIn } from "./phase7Helpers";

const SHOTS = "test-results/phase-os23";
const B = "/api/v1/staff/forecast-sources";

interface SimRiver {
  id: number;
  days: unknown[];
  [k: string]: unknown;
}
const RIVERS = JSON.parse(readFileSync(new URL("./fixtures/os23-rivers-sim.json", import.meta.url), "utf8")) as {
  items: SimRiver[];
};
const SPI = JSON.parse(readFileSync(new URL("./fixtures/os23-spi-sim.json", import.meta.url), "utf8")) as {
  cells: Record<string, unknown[]>;
};
const SETTINGS = {
  glofas_enabled: true,
  glofas_method: "open_meteo",
  probability: 0.3,
  horizon_days: 10,
  river_distance_km: 15,
  alert_from: "moderate",
  spi_enabled: true,
  spi_scales: [1, 3, 6],
  reference_years: 30,
  fire_raise_at: -1.5,
  fire_from_level: 2,
  flood_note: true,
};

const point = ({ days: _days, ...p }: SimRiver) => p;
const G: [number, string, string][] = [
  [13, "بن عروس", "Ben Arous"],
  [14, "منوبة", "Manouba"],
  [15, "نابل", "Nabeul"],
  [31, "باجة", "Béja"],
  [32, "جندوبة", "Jendouba"],
  [33, "الكاف", "Le Kef"],
  [34, "سليانة", "Siliana"],
  [41, "القيروان", "Kairouan"],
  [42, "القصرين", "Kasserine"],
];
const GOUVERNORATS = G.map(([code, ar, fr]) => ({
  code,
  iso_code: `TN-${code}`,
  name: ar,
  name_ar: ar,
  name_fr: fr,
  delegation_count: 10,
}));

async function mockApi(page: Page, opts: { hidden?: string[] } = {}) {
  const m = await baseMock(page);
  await page.route(`${API}/**`, async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const { pathname } = url;
    const method = request.method();
    if (pathname === "/api/v1/geo/gouvernorats") return json(route, GOUVERNORATS);
    if (pathname === "/api/v1/staff/features/mine") return json(route, { granted: [], hidden: opts.hidden ?? [], lent: {} });
    if (pathname === "/api/v1/staff/window/access") return json(route, WINDOW_ACCESS_FULL);
    if (pathname === "/api/v1/staff/window/now") return json(route, { ...WINDOW_NOW, axes: [] });
    if (pathname === "/api/v1/staff/settings")
      return json(route, [
        { key: "forecast.sources", value: SETTINGS, version: 1, updated_by_name: null, updated_at: null, editable: true },
      ]);
    const common = commonAnswer(method, pathname, route);
    if (common) return common;
    if (pathname === `${B}/rivers`)
      return json(route, {
        items: RIVERS.items.map(point),
        attribution: "GloFAS, Copernicus Emergency Management Service",
        simulated: true,
        probability: 0.3,
        horizon_days: 10,
      });
    const one = /\/rivers\/(\d+)$/.exec(pathname);
    if (one) {
      const r = RIVERS.items.find((x) => x.id === Number(one[1]));
      return r ? json(route, { ...r, members: 51 }) : json(route, { detail: "river_point_not_found" }, 404);
    }
    if (pathname === `${B}/spi`) {
      const scale = url.searchParams.get("scale") ?? "3";
      return json(route, {
        scale: Number(scale),
        year: 2026,
        month: 10,
        step_deg: 0.25,
        first_year: 1996,
        last_year: 2025,
        cells: SPI.cells[scale] ?? [],
        simulated: true,
        points_total: 241,
      });
    }
    if (/\/key\/(ewds|open_meteo)$/.test(pathname))
      return json(route, { has_key: false, key_hint: null, last_test_ok: null, last_test_at: null, last_test_detail: null });
    if (method === "GET") return json(route, { items: [], next_cursor: null });
    m.unexpected.push(`${method} ${pathname}`);
    return json(route, { detail: "not_found" }, 404);
  });
  return m;
}

test.describe("OS23: river discharge (GloFAS) and drought (SPI)", () => {
  test.use({ viewport: { width: 1440, height: 1300 } });

  test.beforeEach(async ({ page }) => {
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
  });

  test("the room reads the river points and opens the window of one", async ({ page }) => {
    const m = await mockApi(page);
    await signIn(page, ["ops_manager"], "Sami Operator", { scope_level: "regional", gouvernorat_code: 13 });
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
    await page.goto("/weather/suggestions/rivers");
    await expect(page.getByRole("link", { name: "وادي مليان · مرناق" })).toBeVisible();
    await expect(page.getByRole("link", { name: "تصريف الأودية", exact: true })).toHaveAttribute("aria-current", "page");
    await page.waitForTimeout(600);
    await page.screenshot({ path: `${SHOTS}/os23-page.png`, fullPage: true });
    const axe = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
    expect(axe.violations.filter((v) => v.impact === "serious" || v.impact === "critical").map((v) => v.id)).toEqual([]);
    await page.getByRole("link", { name: "وادي مليان · مرناق" }).click();
    const win = page.locator(".river-window");
    await expect(win.getByRole("heading", { name: "وادي مليان · مرناق" })).toBeVisible();
    await expect(win.locator("svg")).toBeVisible();
    await win.screenshot({ path: `${SHOTS}/os23-window.png` });
    expect(m.unexpected).toEqual([]);
  });

  test("the SPI tab shows the drought of the last months", async ({ page }) => {
    await mockApi(page);
    await signIn(page, ["central_committee"], "Central Room");
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
    await page.goto("/weather/suggestions/rivers/spi");
    await expect(page.getByRole("link", { name: "مؤشر الجفاف SPI" })).toHaveAttribute("aria-current", "page");
    await page.waitForTimeout(600);
    await page.screenshot({ path: `${SHOTS}/os23-spi.png`, fullPage: true });
  });

  test("both are optional layers of the interactive map", async ({ page }) => {
    await mockApi(page);
    await signIn(page, ["central_committee"], "Central Room");
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
    await page.goto("/map?layers=glofas,spi");
    await expect(page.getByRole("checkbox", { name: "تصريف الأودية المتوقّع (GloFAS)" })).toBeChecked();
    await expect(page.getByRole("checkbox", { name: "مؤشر الجفاف SPI" })).toBeChecked();
    await expect(page.getByRole("link", { name: "المصدر: تصريف الأودية" })).toHaveAttribute("href", "/weather/suggestions/rivers");
    await page.waitForTimeout(2500);
    await page.screenshot({ path: `${SHOTS}/os23-map-panel.png` });
    const map = page.locator(".maplibregl-map").first();
    await map.scrollIntoViewIfNeeded();
    await page.waitForTimeout(1500);
    await map.screenshot({ path: `${SHOTS}/os23-map.png` });
  });

  test("the system administrator holds the settings, the key and the points", async ({ page }) => {
    await mockApi(page);
    await signIn(page, ["sysadmin"], "System Admin");
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
    await page.goto("/weather/suggestions/rivers");
    const admin = page.locator("section", { has: page.getByRole("heading", { name: "مفاتيح المصادر ونقاط الأودية" }) }).last();
    await expect(admin).toBeVisible();
    await admin.scrollIntoViewIfNeeded();
    await admin.screenshot({ path: `${SHOTS}/os23-admin.png` });
  });

  test("hidden by the system administrator, the tab and the layers disappear", async ({ page }) => {
    await mockApi(page, { hidden: ["forecast_sources"] });
    await signIn(page, ["ops_manager"], "Sami Operator", { scope_level: "regional", gouvernorat_code: 13 });
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
    await page.goto("/weather/suggestions");
    await expect(page.getByRole("heading", { name: "تنبيهات جوية مقترحة" })).toBeVisible();
    await expect(page.getByRole("link", { name: "تصريف الأودية", exact: true })).toHaveCount(0);
    await page.goto("/map");
    await expect(page.getByRole("checkbox", { name: "تصريف الأودية المتوقّع (GloFAS)" })).toHaveCount(0);
    await expect(page.getByRole("checkbox", { name: "مؤشر الجفاف SPI" })).toHaveCount(0);
  });
});
