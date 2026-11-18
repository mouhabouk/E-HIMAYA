/**
 * OS17, the large screen of a centre, in Chromium with the real MapLibre: the television pairs by a code, reads its
 * board without an agent's sign-in, draws its map with + and − and the satellite, and lifts the banner of a vehicle
 * sent out; the fleet's tab «شاشات العرض» lists the screens, sets the news bar colours and previews the board.
 * Set CENTRE_SCREEN_SHOTS=<folder> to also save the screenshots of the phase report.
 */
import { readFileSync } from "node:fs";
import { expect, test, type Page } from "@playwright/test";
import { E2E_ENV } from "../playwright.config";
import { BASEMAP } from "../src/test/basemapData";

const AR_CONTROLS = { zoomIn: "تكبير", zoomOut: "تصغير", toSatellite: "ساتيليت" };
import { API, baseMock, commonAnswer, json, signIn } from "./phase7Helpers";

// ┏━━ SIMULATION ━━ [SIM] the board of the Sfax Ville centre: vehicles, crews, interventions, programme, news
// ┃ PRODUCTION: GET /api/v1/screen/board answered by the API from the fleet, the shifts, the incidents, the schedule,
// ┃ the weather and what the room wrote (services/api/app/modules/screens). The map style is built from the
// ┃ repository's own geography because the test has no tile server.
// ┗━━━━━━━━━━━━━━━━

const SHOTS = process.env.CENTRE_SCREEN_SHOTS;
const BBOX = [10.45, 34.55, 11.0, 34.95] as const;
type Geo = { type: "FeatureCollection"; features: { geometry: { type: string; coordinates: unknown } | null }[] };

function inBox(c: unknown): boolean {
  if (Array.isArray(c) && typeof c[0] === "number") {
    const [x, y] = c as number[];
    return x !== undefined && y !== undefined && x >= BBOX[0] && x <= BBOX[2] && y >= BBOX[1] && y <= BBOX[3];
  }
  return Array.isArray(c) && c.some(inBox);
}

function layer(path: string): Geo {
  const all = JSON.parse(readFileSync(new URL(`../../../${path}`, import.meta.url), "utf8")) as Geo;
  return { type: "FeatureCollection", features: all.features.filter((f) => f.geometry && inBox(f.geometry.coordinates)) };
}

function style() {
  return {
    version: 8,
    sources: {
      gov: { type: "geojson", data: layer("services/api/seed/geo/tn_gouvernorats.geojson") },
      rail: { type: "geojson", data: layer("data/osm/layers/railways_enriched.geojson") },
    },
    layers: [
      { id: "background", type: "background", paint: { "background-color": "#e6f0fa" } },
      { id: "land", type: "fill", source: "gov", paint: { "fill-color": "#f6f7f3" } },
      { id: "railway", type: "line", source: "rail", paint: { "line-color": "#3e4657", "line-width": 1.5, "line-dasharray": [3, 2] } },
      { id: "boundary-state", type: "line", source: "gov", paint: { "line-color": "#aeb6c4", "line-width": 1.2 } },
    ],
  };
}

const ago = (minutes: number) => new Date(Date.now() - minutes * 60_000).toISOString();
const SFAX = { ar: "صفاقس", fr: "Sfax" };

function vehicle(id: string, label: string, kind: string, state: string, over: Record<string, unknown> = {}) {
  return {
    id,
    label,
    code: null,
    kind,
    category: null,
    category_name: null,
    state,
    step: null,
    since: null,
    incident_id: null,
    leader: null,
    crew: null,
    unit: { ar: "مركز صفاقس المدينة", fr: "Centre Sfax Ville" },
    host: null,
    guest: false,
    out_reason: null,
    position: null,
    ...over,
  };
}

function board(settings: Record<string, unknown> = {}, extra: Record<string, unknown> = {}) {
  return {
    screen: {
      id: "s-1",
      name: "قاعة مركز صفاقس المدينة",
      content: "centre",
      settings: {
        pages: ["board"],
        seconds: 20,
        dispatch: true,
        sound: false,
        night: "never",
        names: "initials",
        lang: "ar",
        ticker_theme: "navy",
        ticker_speed: "normal",
        programme: true,
        ...settings,
      },
    },
    now: new Date().toISOString(),
    centre: { id: "u-1", name: { ar: "مركز صفاقس المدينة [SIM]", fr: "Centre Sfax Ville [SIM]" }, lat: 34.74, lon: 10.76 },
    gouvernorat: { code: 61, name: SFAX },
    states: { ready: 4, assigned: 3, reinforcement: 1, maintenance: 1, broken: 1 },
    vehicles: [
      vehicle("v1", "إسعاف 1", "ambulance", "assigned", { step: "on_scene", since: ago(14), incident_id: "i-1", leader: "م. الطرابلسي", crew: 3, position: { lat: 34.765, lon: 10.712 } }),
      vehicle("v2", "إطفاء 2", "fire_engine", "assigned", { step: "en_route", since: ago(4), incident_id: "i-2", leader: "ع. الشابي", crew: 5, position: { lat: 34.71, lon: 10.74 } }),
      vehicle("v3", "صهريج 1", "water_tanker", "assigned", { step: "en_route", since: ago(3), incident_id: "i-2", leader: "ك. بن صالح", crew: 2, position: { lat: 34.725, lon: 10.752 } }),
      vehicle("v4", "إسعاف 2", "ambulance", "ready", { leader: "س. القلال", crew: 3, position: { lat: 34.741, lon: 10.762 } }),
      vehicle("v5", "إطفاء 1", "fire_engine", "ready", { leader: "ن. الزواري", crew: 5 }),
      vehicle("v6", "إنقاذ 1", "rescue_vehicle", "ready", { leader: "ه. العياري", crew: 4 }),
      vehicle("v7", "قيادة 1", "command_vehicle", "ready", { crew: 2, leader: "ر. المزغني" }),
      vehicle("v8", "إسعاف 3", "ambulance", "reinforcement", { host: { ar: "مركز ساقية الزيت", fr: "Centre Sakiet Ezzit" } }),
      vehicle("v9", "إطفاء 3", "fire_engine", "maintenance", { out_reason: "مراجعة المضخة" }),
      vehicle("v10", "إسعاف 4", "ambulance", "broken", { out_reason: "عطب في المكابح" }),
    ],
    incidents: [
      {
        id: "i-1",
        category: "traffic_accident",
        classification: null,
        severity: 4,
        level: null,
        opened_at: ago(16),
        delegation: { ar: "صفاقس الغربية", fr: "Sfax Ouest" },
        vehicles: [{ label: "إسعاف 1", step: "on_scene" }],
        position: { lat: 34.766, lon: 10.71 },
      },
      {
        id: "i-2",
        category: "fire",
        classification: null,
        severity: 3,
        level: null,
        opened_at: ago(6),
        delegation: { ar: "صفاقس الجنوبية", fr: "Sfax Sud" },
        vehicles: [
          { label: "إطفاء 2", step: "en_route" },
          { label: "صهريج 1", step: "en_route" },
        ],
        position: { lat: 34.705, lon: 10.735 },
      },
    ],
    dispatch: [],
    duty: { availability: { on_duty: 24, mission: 3, rest: 9, leave: 4, sick: 1, training: 2 }, teams: 3, crew: 29 },
    programme: [
      { id: "p1", activity: "drill", title: "تمرين إخلاء بالمعهد الثانوي", starts_at: "09:00", ends_at: "11:00", place: "طريق المطار" },
      { id: "p2", activity: "inspection", title: "معاينة وقائية لمركب تجاري", starts_at: "14:30", ends_at: "16:00", place: null },
      { id: "p3", activity: "training", title: "تكوين الإسعافات الأولية", starts_at: "17:00", ends_at: "19:00", place: "قاعة المركز" },
    ],
    weather: {
      time: new Date().toISOString(),
      temperature_c: 24,
      wind_speed_kmh: 22,
      wind_gust_kmh: 35,
      wind_direction_deg: 300,
      relative_humidity_pct: 41,
      fire_danger: { class: "high", fwi: 27 },
      weather_code: 2,
      readiness_level: 2,
      simulated: true,
    },
    basemap: BASEMAP,
    pinned: [
      { id: "n1", kind: "pinned", text: "الطريق الحزامية كلم 4 مغلقة للأشغال حتى الجمعة", since: ago(300) },
      { id: "n2", kind: "pinned", text: "مستشفى الهادي شاكر: الاستعجالي يستقبل الحالات الحرجة فقط", since: ago(120) },
    ],
    ticker: [
      { id: "t1", kind: "alert", text: "[SIM] نشرة خاصة: رياح قوية على السواحل بعد الظهر", severity: "warning", label: "تنبيه", tone: "red", icon: "warning" },
      { id: "t2", kind: "handover", text: "صهريج 2 في الصيانة إلى الغد، إسعاف 3 في تعزيز ساقية الزيت", label: "تسليم المناوبة", tone: "teal", icon: "schedule" },
      { id: "t3", kind: "leader_instruction", text: "التثبت من معدات التنفس قبل كل خروج", label: "تعليمات رئيس الفرقة", tone: "purple", icon: "groups" },
      { id: "t5", kind: "director_instruction", text: "رفع درجة التأهب إلى المستوى 2 ابتداء من الساعة 14:00", label: "تعليمات المدير الجهوي", tone: "navy", icon: "policy" },
      { id: "t4", kind: "news", text: "تمرين جهوي يوم السبت بميناء صفاقس", label: "خبر", tone: "sky", icon: "campaign" },
    ],
    directives: [],
    regions: [],
    units: [
      { id: "u-1", name: { ar: "مركز صفاقس المدينة", fr: "Centre Sfax Ville" }, lat: 34.74, lon: 10.76, ours: true },
      { id: "u-2", name: { ar: "مركز ساقية الزيت", fr: "Centre Sakiet Ezzit" }, lat: 34.8, lon: 10.76, ours: false },
      { id: "u-3", name: { ar: "مركز طينة", fr: "Centre Thyna" }, lat: 34.67, lon: 10.69, ours: false },
    ],
    ...extra,
  };
}

const KINDS = (
  [
    ["central_directive", "توجيهات قيادية من القاعة المركزية", "ticker", "red", "crisisAlert"],
    ["alert", "تنبيه", "ticker", "red", "warning"],
    ["handover", "تسليم المناوبة", "ticker", "teal", "schedule"],
    ["leader_instruction", "تعليمات رئيس الفرقة", "ticker", "purple", "groups"],
    ["director_instruction", "تعليمات المدير الجهوي", "ticker", "navy", "policy"],
    ["news", "خبر", "ticker", "sky", "campaign"],
    ["info", "معلومة", "ticker", "slate", "description"],
    ["pinned", "معطى مهم", "pinned", "amber", "keep"],
  ] as const
).map(([key, ar, place, tone, icon], i) => ({ key, name: { ar }, place, tone, icon, sort: (i + 1) * 10, active: true, builtin: true, urgent: key === "central_directive", gouvernorat_code: null, updated_by_name: null, version: 1 }));

async function mockTelevision(page: Page, answer: () => unknown, opts: { token?: string | null } = {}) {
  const base = await baseMock(page);
  await page.route(E2E_ENV.VITE_MAP_STYLE_URL, (route) => json(route, style()));
  let paired = false;
  await page.route(`${API}/**`, (route) => {
    const request = route.request();
    const { pathname } = new URL(request.url());
    if (pathname === "/api/v1/screen/board") {
      expect(request.headers()["x-screen-token"]).toBeTruthy();
      return json(route, answer());
    }
    if (pathname === "/api/v1/screen/pairings" && request.method() === "POST")
      return json(route, { id: "p-1", code: "K7Q-4M2", secret: "sec", expires_at: new Date(Date.now() + 600_000).toISOString() }, 201);
    if (pathname === "/api/v1/screen/pairings/p-1") {
      expect(request.headers()["x-pairing-secret"]).toBe("sec");
      return json(route, paired ? { status: "paired", token: "tok", name: "قاعة" } : { status: "waiting" });
    }
    // The television never calls the staff API.
    base.unexpected.push(`${request.method()} ${pathname}`);
    return json(route, { detail: "authentication_required" }, 401);
  });
  if (opts.token !== null)
    await page.addInitScript((t) => window.localStorage.setItem("ehimaya.screen.token", t), opts.token ?? "tok");
  return { base, pair: () => (paired = true) };
}

const shot = async (page: Page, name: string) => {
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/${name}.png` });
};

test.describe("the television", () => {
  test.use({ viewport: { width: 1920, height: 1080 } });

  test("pairs by a code, then reads its board without a sign-in", async ({ page }) => {
    const tv = await mockTelevision(page, () => board(), { token: null });
    await page.goto("/screen");
    await expect(page.getByText("K7Q-4M2")).toBeVisible();
    await shot(page, "cs-05-pair-tv");
    tv.pair();
    await expect(page.getByText("إطفاء 2", { exact: true })).toBeVisible({ timeout: 10_000 });
    await expect(page.getByText("قاعة مركز صفاقس المدينة")).toHaveCount(0);
    await expect(page.locator(".sb-ticker")).toContainText("تسليم المناوبة");
    await expect(page.locator(".sb-ticker")).toHaveClass(/sb-ticker--ltr-in/);
    await page.waitForTimeout(1500);
    await shot(page, "cs-01-board");
    expect(tv.base.unexpected).toEqual([]);
  });

  test("darkens at night, reads in French with the bar from the right and the room's colours", async ({ page }) => {
    await mockTelevision(page, () => board({ night: "always", lang: "fr", ticker_theme: "amber" }));
    await page.goto("/screen");
    await expect(page.locator(".sb.sb--night")).toBeVisible();
    await expect(page.locator(".sb-ticker")).toHaveClass(/sb-ticker--rtl-in/);
    const colours = await page.locator(".sb-ticker").evaluate((el) => [getComputedStyle(el).color, getComputedStyle(el).backgroundColor]);
    expect(colours).toEqual(["rgb(24, 32, 56)", "rgb(245, 180, 0)"]);
    await page.waitForTimeout(1500);
    await shot(page, "cs-02-night");
  });

  test("sizes its news bar in step with the board, and the board gives it the room", async ({ page }) => {
    const heights: Record<string, number> = {};
    for (const size of ["small", "large"] as const) {
      await mockTelevision(page, () => board({ ticker_size: size, ticker_theme: "red" }));
      await page.goto("/screen");
      const bar = page.locator(".sb-ticker");
      await expect(bar).toHaveClass(new RegExp(`sb-ticker--${size}`));
      heights[size] = (await bar.boundingBox())?.height ?? 0;
      // Nothing of the board slides under the bar.
      const [barTop, boardBottom] = await page.evaluate(() => [
        document.querySelector(".sb-ticker")?.getBoundingClientRect().top ?? 0,
        Math.max(...[...document.querySelectorAll(".sb-panel")].map((e) => e.getBoundingClientRect().bottom)),
      ]);
      expect(boardBottom).toBeLessThanOrEqual(barTop + 1);
      await page.waitForTimeout(1200);
      await shot(page, `cs-14-ticker-${size}`);
    }
    expect(heights.large).toBeGreaterThan((heights.small ?? 0) * 1.3);
  });

  test("draws its map with + and −, hand panning and the satellite when online", async ({ page }) => {
    const errors: string[] = [];
    page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
    await mockTelevision(page, () => board({ pages: ["map"] }));
    await page.goto("/screen");
    const map = page.locator(".sb-map canvas.maplibregl-canvas");
    await expect(map).toBeVisible({ timeout: 15_000 });
    // The platform's shared control, at the television's size.
    await expect(page.locator(".map-controls--tv")).toBeVisible();
    await expect(page.getByRole("button", { name: AR_CONTROLS.zoomIn })).toBeVisible();
    await expect(page.getByRole("button", { name: AR_CONTROLS.zoomOut })).toBeVisible();
    await page.waitForTimeout(2500);
    await shot(page, "cs-03-map");
    await page.getByRole("button", { name: AR_CONTROLS.toSatellite }).click();
    await page.waitForTimeout(1500);
    await shot(page, "cs-03b-satellite");
    expect(errors.filter((e) => !e.includes("Failed to load resource"))).toEqual([]);
  });

  test("lifts the banner of a vehicle sent out", async ({ page }) => {
    const out = {
      dispatch: [
        {
          id: "a-9",
          incident_id: "i-3",
          at: new Date().toISOString(),
          category: "fire",
          classification: null,
          delegation: { ar: "ساقية الدائر", fr: "Sakiet Eddaier" },
          vehicles: ["إطفاء 1", "صهريج 2"],
        },
      ],
    };
    await mockTelevision(page, () => board({}, out));
    await page.goto("/screen");
    await expect(page.getByRole("alert")).toContainText("إطفاء 1");
    await page.waitForTimeout(800);
    await shot(page, "cs-04-dispatch");
  });
});

test("the fleet's tab lists the screens, sets the news bar colours and previews the board", async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 900 });
  await baseMock(page);
  await page.route(E2E_ENV.VITE_MAP_STYLE_URL, (route) => json(route, style()));
  const screens = [
    {
      id: "s-1",
      name: "قاعة مركز صفاقس المدينة",
      content: "centre",
      unit: { id: "u-1", name: { ar: "مركز صفاقس المدينة", fr: "Centre Sfax Ville" } },
      gouvernorat_code: 61,
      settings: board().screen.settings,
      paired: true,
      online: true,
      last_seen_at: new Date().toISOString(),
      device_label: "Android TV · Chrome",
      paired_by_name: "سامي الفقي",
      created_at: ago(600),
      version: 3,
    },
    {
      id: "s-2",
      name: "قاعة العمليات الجهوية",
      content: "gouvernorat",
      unit: null,
      gouvernorat_code: 61,
      settings: board().screen.settings,
      paired: true,
      online: false,
      last_seen_at: ago(240),
      device_label: "Smart TV",
      paired_by_name: "سامي الفقي",
      created_at: ago(2000),
      version: 1,
    },
  ];
  const items = [
    { id: "n1", kind: "pinned", text: { ar: "الطريق الحزامية كلم 4 مغلقة للأشغال حتى الجمعة" }, gouvernorat_code: 61, unit: null, starts_at: ago(300), ends_at: null, created_by_name: "سامي الفقي", created_at: ago(300), updated_by_name: null, updated_at: null, version: 1, central: false, targets: null },
    { id: "t2", kind: "handover", text: { ar: "تسليم المناوبة: صهريج 2 في الصيانة إلى الغد" }, gouvernorat_code: 61, unit: { id: "u-1", name: { ar: "مركز صفاقس المدينة", fr: "Centre Sfax Ville" } }, starts_at: ago(60), ends_at: null, created_by_name: "ليلى بن عمر", created_at: ago(60), updated_by_name: null, updated_at: null, version: 1, central: false, targets: null },
  ];
  await page.route(`${API}/**`, (route) => {
    const request = route.request();
    const { pathname } = new URL(request.url());
    const common = commonAnswer(request.method(), pathname, route);
    if (common) return common;
    if (pathname === "/api/v1/staff/screens") return json(route, screens);
    if (pathname === "/api/v1/staff/screens/items") return json(route, items);
    if (pathname === "/api/v1/staff/screens/kinds") return json(route, KINDS);
    if (pathname === "/api/v1/staff/screens/s-1/board") return json(route, board());
    if (pathname === "/api/v1/staff/fleet/vehicles") return json(route, { items: [], can_edit: false, can_set_state: true, can_maintain: false });
    if (pathname === "/api/v1/staff/inventory/units") return json(route, { items: [] });
    return json(route, { detail: "not_found" }, 404);
  });
  await signIn(page, ["ops_manager"], "سامي الفقي", { scope_level: "regional", gouvernorat_code: 61 });
  await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
  await page.goto("/fleet/screens");
  await expect(page.getByRole("cell", { name: "مركز صفاقس المدينة" })).toBeVisible({ timeout: 15_000 });
  await expect(page.getByText("متصلة", { exact: true })).toBeVisible();
  await shot(page, "cs-06-screens");
  await page.getByRole("button", { name: "ربط شاشة" }).click();
  await page.getByLabel("الرمز الظاهر على الشاشة").fill("K7Q-4M2");
  await page.getByLabel("اسم الشاشة").fill("قاعة مركز طينة");
  await shot(page, "cs-07-pair-dialog");
  await page.getByRole("button", { name: "إلغاء" }).first().click();
  await page.getByRole("row", { name: /قاعة مركز صفاقس المدينة/ }).getByRole("button", { name: "الإعدادات" }).click();
  await page.getByText("أحمر", { exact: true }).click();
  await page.locator(".sb-swatches").scrollIntoViewIfNeeded();
  await shot(page, "cs-09-settings");
  await page.getByRole("button", { name: "إلغاء" }).first().click();
  await page.getByRole("row", { name: /قاعة مركز صفاقس المدينة/ }).getByRole("button", { name: "معاينة" }).click();
  await expect(page.locator(".sb-previewbox .sb")).toBeVisible();
  await page.locator(".sb-previewbox").scrollIntoViewIfNeeded();
  await page.waitForTimeout(800);
  await shot(page, "cs-10-preview");
});

test("the room writes a line under an axis, updates it, and a manager adds an axis", async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 1500 });
  await baseMock(page);
  const kinds: Record<string, unknown>[] = [...KINDS];
  const items: Record<string, unknown>[] = [
    { id: "t3", kind: "leader_instruction", text: { ar: "التثبت من معدات التنفس قبل كل خروج" }, gouvernorat_code: 61, unit: null, starts_at: ago(90), ends_at: null, created_by_name: "ع. الشابي", created_at: ago(90), updated_by_name: null, updated_at: null, version: 1, central: false, targets: null },
    { id: "t5", kind: "director_instruction", text: { ar: "رفع درجة التأهب إلى المستوى 2 ابتداء من الساعة 14:00" }, gouvernorat_code: 61, unit: null, starts_at: ago(40), ends_at: null, created_by_name: "المدير الجهوي", created_at: ago(40), updated_by_name: null, updated_at: null, version: 1, central: false, targets: null },
    { id: "t2", kind: "handover", text: { ar: "صهريج 2 في الصيانة إلى الغد" }, gouvernorat_code: 61, unit: null, starts_at: ago(60), ends_at: null, created_by_name: "ليلى بن عمر", created_at: ago(60), updated_by_name: null, updated_at: null, version: 2, central: false, targets: null },
  ];
  const patches: unknown[] = [];
  await page.route(`${API}/**`, async (route) => {
    const request = route.request();
    const { pathname } = new URL(request.url());
    const common = commonAnswer(request.method(), pathname, route);
    if (common) return common;
    if (pathname === "/api/v1/staff/screens") return json(route, []);
    if (pathname === "/api/v1/staff/screens/items") return json(route, items);
    if (pathname.startsWith("/api/v1/staff/screens/items/") && request.method() === "PATCH") {
      const body = request.postDataJSON() as Record<string, unknown>;
      patches.push(body);
      const it = items.find((x) => pathname.endsWith(String(x.id)));
      if (it) Object.assign(it, { kind: body.kind, text: body.text, updated_by_name: "سامي الفقي", updated_at: new Date().toISOString(), version: Number(it.version) + 1 });
      return json(route, it);
    }
    if (pathname === "/api/v1/staff/screens/kinds" && request.method() === "POST") {
      const body = request.postDataJSON() as Record<string, unknown>;
      const k = { key: "k_roads", ...body, sort: 80, active: true, builtin: false, urgent: false, gouvernorat_code: 61, updated_by_name: "سامي الفقي", version: 1 };
      kinds.push(k);
      return json(route, k, 201);
    }
    if (pathname === "/api/v1/staff/screens/kinds") return json(route, kinds);
    if (pathname === "/api/v1/staff/fleet/vehicles") return json(route, { items: [], can_edit: false, can_set_state: true, can_maintain: false });
    if (pathname === "/api/v1/staff/inventory/units") return json(route, { items: [] });
    return json(route, { detail: "not_found" }, 404);
  });
  await signIn(page, ["ops_manager"], "سامي الفقي", { scope_level: "regional", gouvernorat_code: 61 });
  await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
  await page.goto("/fleet/screens");
  const card = page.locator("section.card").filter({ has: page.getByRole("heading", { name: "ما تحمله الشاشات" }) });

  // 1. A new line: the axis is chosen among the chips, each with its colour and icon.
  await page.getByText("تعليمات المدير الجهوي", { exact: true }).first().click();
  await page.getByLabel("النص بالعربية").fill("منع الخروج بالشاحنات الثقيلة عبر الطريق الحزامية إلى إشعار آخر");
  await expect(page.getByRole("radio", { name: /تعليمات المدير الجهوي/ })).toBeChecked();
  if (SHOTS) await card.screenshot({ path: `${SHOTS}/cs-11-items-axis.png` });

  // 2. «تحيين»: a published line comes back into the form; the axis and the text change.
  await page.getByLabel("النص بالعربية").fill("");
  await card.getByRole("listitem").filter({ hasText: "صهريج 2" }).getByRole("button", { name: "تحيين" }).click();
  await expect(page.getByText("تحيين خبر منشور")).toBeVisible();
  await page.getByLabel("النص بالعربية").fill("صهريج 2 عاد إلى الخدمة، إسعاف 3 في تعزيز ساقية الزيت");
  if (SHOTS) await card.screenshot({ path: `${SHOTS}/cs-12-item-update.png` });
  await page.getByRole("button", { name: "حفظ التحيين" }).click();
  await expect(card.getByText("صهريج 2 عاد إلى الخدمة، إسعاف 3 في تعزيز ساقية الزيت")).toBeVisible();
  expect(patches[0]).toMatchObject({ version: 2, kind: "handover" });

  // 3. «إدارة المحاور»: a manager adds an axis with its colour and icon; it joins the chips.
  await page.getByRole("button", { name: "إدارة المحاور" }).click();
  await page.getByLabel("اسم المحور بالعربية").fill("حالة الطرقات");
  await page.getByText("كهرماني", { exact: true }).click();
  await page.getByRole("radio", { name: "خريطة" }).check({ force: true });
  await page.setViewportSize({ width: 1366, height: 2300 });
  if (SHOTS) await page.locator(".inline-dialog").filter({ has: page.locator(".sb-kindsmgr") }).screenshot({ path: `${SHOTS}/cs-13-kinds.png` });
  await page.getByRole("button", { name: "إضافة محور" }).click();
  await expect(page.getByRole("radio", { name: /حالة الطرقات/ })).toBeVisible();
});

const GOVS: [number, string][] = [
  [11, "تونس"], [12, "أريانة"], [13, "بن عروس"], [14, "منوبة"], [21, "نابل"], [22, "زغوان"], [23, "بنزرت"], [31, "باجة"],
  [32, "جندوبة"], [33, "الكاف"], [34, "سليانة"], [41, "القيروان"], [42, "القصرين"], [43, "سيدي بوزيد"], [51, "سوسة"], [52, "المنستير"],
  [53, "المهدية"], [61, "صفاقس"], [71, "قفصة"], [72, "توزر"], [73, "قبلي"], [81, "قابس"], [82, "مدنين"], [83, "تطاوين"],
];

const DIRECTIVE = {
  id: "d1",
  kind: "central_directive",
  text: "رفع درجة التأهب إلى المستوى 3 بالولايات الساحلية ابتداء من الساعة 18:00",
  label: "توجيهات قيادية من القاعة المركزية",
  tone: "red",
  icon: "crisisAlert",
  urgent: true,
  central: true,
};

test("the central room's directive crosses the board of the gouvernorats it was sent to", async ({ page }) => {
  const b = board({}, {});
  await mockTelevision(page, () => ({ ...b, directives: [DIRECTIVE], ticker: [DIRECTIVE, ...b.ticker] }));
  await page.goto("/screen");
  await expect(page.locator(".sb-directive")).toContainText("رفع درجة التأهب");
  await page.waitForTimeout(1200);
  await shot(page, "cs-15-directive");
});

test("the central room has its own screen: every gouvernorat on one board", async ({ page }) => {
  const regions = GOVS.map(([code, ar], i) => ({
    code,
    name: { ar, fr: ar },
    states: { ready: 6 + (i % 5), assigned: i % 4, reinforcing: i % 3 === 0 ? 1 : 0, broken: i % 7 === 0 ? 1 : 0, maintenance: i % 5 === 0 ? 1 : 0 },
    incidents: i % 4,
  }));
  const b = board({}, {});
  await mockTelevision(page, () => ({
    ...b,
    screen: { ...b.screen, content: "national", name: "القاعة المركزية" },
    centre: null,
    gouvernorat: { code: null, name: null },
    vehicles: [],
    weather: null,
    programme: [],
    pinned: [],
    regions,
    directives: [DIRECTIVE],
    ticker: [DIRECTIVE, ...b.ticker],
    units: [],
  }));
  await page.goto("/screen");
  await expect(page.getByText("سيدي بوزيد")).toBeVisible();
  await page.waitForTimeout(1200);
  await shot(page, "cs-16-central-screen");
});

test("the central room sends a directive to chosen gouvernorats; a gouvernorat reads it without changing it", async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 1700 });
  await baseMock(page);
  const items: Record<string, unknown>[] = [
    { id: "d1", kind: "central_directive", text: { ar: DIRECTIVE.text }, gouvernorat_code: null, central: true, targets: [51, 52, 53, 61], unit: null, starts_at: ago(20), ends_at: null, created_by_name: "القاعة المركزية", created_at: ago(20), updated_by_name: null, updated_at: null, version: 1 },
    { id: "t2", kind: "handover", text: { ar: "صهريج 2 في الصيانة إلى الغد" }, gouvernorat_code: 61, central: false, targets: null, unit: null, starts_at: ago(60), ends_at: null, created_by_name: "ليلى بن عمر", created_at: ago(60), updated_by_name: null, updated_at: null, version: 1 },
  ];
  const posted: unknown[] = [];
  await page.route(`${API}/**`, async (route) => {
    const request = route.request();
    const { pathname } = new URL(request.url());
    if (pathname === "/api/v1/geo/gouvernorats") {
      return json(route, GOVS.map(([code, ar]) => ({ code, iso_code: `TN-${code}`, name: ar, name_ar: ar, name_fr: ar, delegation_count: 10 })));
    }
    const common = commonAnswer(request.method(), pathname, route);
    if (common) return common;
    if (pathname === "/api/v1/staff/screens") return json(route, []);
    if (pathname === "/api/v1/staff/screens/items" && request.method() === "POST") {
      posted.push(request.postDataJSON());
      return json(route, items[0], 201);
    }
    if (pathname === "/api/v1/staff/screens/items") return json(route, items);
    if (pathname === "/api/v1/staff/screens/kinds") return json(route, KINDS);
    if (pathname === "/api/v1/staff/fleet/vehicles") return json(route, { items: [], can_edit: false, can_set_state: true, can_maintain: false });
    if (pathname === "/api/v1/staff/inventory/units") return json(route, { items: [] });
    return json(route, { detail: "not_found" }, 404);
  });
  await signIn(page, ["ops_manager"], "القاعة المركزية", { scope_level: "national" });
  await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
  await page.goto("/fleet/screens");
  const card = page.locator("section.card").filter({ has: page.getByRole("heading", { name: "ما تحمله الشاشات" }) });
  await expect(page.getByRole("radio", { name: /توجيهات قيادية من القاعة المركزية/ })).toBeChecked({ timeout: 15_000 });
  await page.getByText("ولايات مختارة", { exact: true }).click();
  for (const name of ["سوسة", "المنستير", "المهدية", "صفاقس"]) await page.getByRole("checkbox", { name }).check();
  await page.getByLabel("النص بالعربية").fill(DIRECTIVE.text);
  if (SHOTS) await card.screenshot({ path: `${SHOTS}/cs-17-central-send.png` });
  await page.getByRole("button", { name: "إضافة", exact: true }).click();
  await expect.poll(() => posted.length).toBe(1);
  expect(posted[0]).toMatchObject({ kind: "central_directive", targets: [51, 52, 53, 61] });
});


test("the central room unticks one gouvernorat and updates: the line stays for the others", async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 1700 });
  await baseMock(page);
  // Yamen 2026-11-18: several lines at once, each to its own gouvernorats: Sousse and Gabès, all of them, Nabeul.
  const line = (id: string, ar: string, targets: number[] | null, minutes: number) => ({ id, kind: "central_directive", text: { ar }, gouvernorat_code: null, central: true, targets, unit: null, starts_at: ago(minutes), ends_at: null, created_by_name: "القاعة المركزية", created_at: ago(minutes), updated_by_name: null, updated_at: null, version: 1 });
  const directive = line("d1", "[SIM] متابعة حالة البحر في سوسة وقابس وتأمين الشواطئ", [51, 81], 30);
  const lines = [line("d3", "[SIM] تعزيز فرق الإنقاذ في نابل بوحدتين", [21], 5), line("d2", DIRECTIVE.text, null, 15), directive];
  const patched: Record<string, unknown>[] = [];
  await page.route(`${API}/**`, async (route) => {
    const request = route.request();
    const { pathname } = new URL(request.url());
    if (pathname === "/api/v1/geo/gouvernorats") {
      return json(route, GOVS.map(([code, ar]) => ({ code, iso_code: `TN-${code}`, name: ar, name_ar: ar, name_fr: ar, delegation_count: 10 })));
    }
    const common = commonAnswer(request.method(), pathname, route);
    if (common) return common;
    if (pathname === "/api/v1/staff/screens") return json(route, []);
    if (pathname === "/api/v1/staff/screens/items/d1" && request.method() === "PATCH") {
      const body = request.postDataJSON() as { targets: number[] };
      patched.push(body);
      Object.assign(directive, { targets: body.targets, version: 2, updated_by_name: "القاعة المركزية", updated_at: new Date().toISOString() });
      return json(route, directive);
    }
    if (pathname === "/api/v1/staff/screens/items") return json(route, lines);
    if (pathname === "/api/v1/staff/screens/kinds") return json(route, KINDS);
    if (pathname === "/api/v1/staff/fleet/vehicles") return json(route, { items: [], can_edit: false, can_set_state: true, can_maintain: false });
    if (pathname === "/api/v1/staff/inventory/units") return json(route, { items: [] });
    return json(route, { detail: "not_found" }, 404);
  });
  await signIn(page, ["ops_manager"], "القاعة المركزية", { scope_level: "national" });
  await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
  await page.goto("/fleet/screens");
  const card = page.locator("section.card").filter({ has: page.getByRole("heading", { name: "ما تحمله الشاشات" }) });
  await expect(card.locator(".sb-items > li")).toHaveCount(3, { timeout: 15_000 });
  if (SHOTS) await card.locator(".sb-items").screenshot({ path: `${SHOTS}/cs-20-central-three.png` });
  await card.getByRole("listitem").filter({ hasText: "سوسة وقابس" }).getByRole("button", { name: "تحيين" }).click();
  await expect(page.getByRole("checkbox", { name: "قابس" })).toBeChecked();
  await page.getByRole("checkbox", { name: "قابس" }).uncheck();
  if (SHOTS) await card.screenshot({ path: `${SHOTS}/cs-18-central-untick.png` });
  await page.getByRole("button", { name: "حفظ التحيين" }).click();
  await expect.poll(() => patched.length).toBe(1);
  expect(patched[0]).toMatchObject({ version: 1, targets: [51] });
  const first = card.getByRole("listitem").filter({ hasText: "سوسة وقابس" });
  await expect(first.locator(".pill").filter({ hasText: "·" })).toHaveText("من القاعة المركزية · سوسة");
  // The other two lines are untouched.
  await expect(card.locator(".sb-items > li")).toHaveCount(3);
  if (SHOTS) await card.screenshot({ path: `${SHOTS}/cs-19-central-updated.png` });
});

test("the central room adds an axis of its own beside its directives", async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 2300 });
  await baseMock(page);
  const kinds: Record<string, unknown>[] = [...KINDS];
  const added: Record<string, unknown>[] = [];
  const removed: string[] = [];
  const weekLines = [{ id: "w1", kind: "k_week", text: { ar: "[SIM] مراجعة خطط الإخلاء في المؤسسات التربوية" }, gouvernorat_code: null, central: true, targets: null, unit: null, starts_at: ago(10), ends_at: null, created_by_name: "القاعة المركزية", created_at: ago(10), updated_by_name: null, updated_at: null, version: 1 }];
  await page.route(`${API}/**`, async (route) => {
    const request = route.request();
    const { pathname } = new URL(request.url());
    if (pathname === "/api/v1/geo/gouvernorats") {
      return json(route, GOVS.map(([code, ar]) => ({ code, iso_code: `TN-${code}`, name: ar, name_ar: ar, name_fr: ar, delegation_count: 10 })));
    }
    const common = commonAnswer(request.method(), pathname, route);
    if (common) return common;
    if (pathname === "/api/v1/staff/screens") return json(route, []);
    if (pathname === "/api/v1/staff/screens/kinds" && request.method() === "POST") {
      const body = request.postDataJSON() as Record<string, unknown>;
      added.push(body);
      const k = { key: "k_week", ...body, place: "ticker", sort: 90, active: true, builtin: false, urgent: false, gouvernorat_code: null, updated_by_name: "القاعة المركزية", version: 1 };
      kinds.push(k);
      return json(route, k, 201);
    }
    if (pathname === "/api/v1/staff/screens/kinds/k_week" && request.method() === "DELETE") {
      removed.push("k_week");
      kinds.splice(kinds.findIndex((k) => k.key === "k_week"), 1);
      return route.fulfill({ status: 204 });
    }
    if (pathname === "/api/v1/staff/screens/kinds") return json(route, kinds);
    if (pathname === "/api/v1/staff/screens/items") return json(route, removed.length ? [] : weekLines);
    if (pathname === "/api/v1/staff/fleet/vehicles") return json(route, { items: [], can_edit: false, can_set_state: true, can_maintain: false });
    return json(route, { detail: "not_found" }, 404);
  });
  await signIn(page, ["ops_manager"], "القاعة المركزية", { scope_level: "national" });
  await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
  await page.goto("/fleet/screens");
  await page.getByRole("button", { name: "إدارة المحاور" }).click({ timeout: 15_000 });
  await page.getByLabel("اسم المحور بالعربية").fill("تعليمات هذا الأسبوع");
  await page.getByText("كهرماني", { exact: true }).click();
  const dialog = page.locator(".inline-dialog").filter({ has: page.locator(".sb-kindsmgr") });
  if (SHOTS) await dialog.screenshot({ path: `${SHOTS}/cs-21-central-axis.png` });
  await page.getByRole("button", { name: "إضافة محور" }).click();
  await expect.poll(() => added.length).toBe(1);
  await expect(dialog.getByText("خاص بالقاعة المركزية")).toBeVisible();
  await expect(page.getByRole("radio", { name: /تعليمات هذا الأسبوع/ })).toBeVisible();
  await page.getByRole("button", { name: /إغلاق/ }).first().click();
  const card = page.locator("section.card").filter({ has: page.getByRole("heading", { name: "ما تحمله الشاشات" }) });
  await page.getByRole("radio", { name: /تعليمات هذا الأسبوع/ }).check({ force: true });
  if (SHOTS) await card.locator(".sb-itemform").screenshot({ path: `${SHOTS}/cs-22-central-axis-pick.png` });

  // Yamen 2026-11-18: the room removes an axis it added (a built-in one offers no removal), after a confirmation.
  await page.getByRole("button", { name: "إدارة المحاور" }).click();
  const row = dialog.getByRole("listitem").filter({ hasText: "تعليمات هذا الأسبوع" });
  await expect(dialog.getByRole("listitem").filter({ hasText: "تنبيه" }).getByRole("button", { name: "حذف" })).toHaveCount(0);
  await row.getByRole("button", { name: "حذف" }).click();
  await expect(row.getByRole("alert")).toContainText("(1)");
  if (SHOTS) await row.screenshot({ path: `${SHOTS}/cs-23-axis-remove.png` });
  await row.getByRole("button", { name: "تأكيد الحذف" }).click();
  await expect.poll(() => removed.length).toBe(1);
  await expect(dialog.getByText("تعليمات هذا الأسبوع")).toHaveCount(0);
  await expect(page.getByText("مراجعة خطط الإخلاء")).toHaveCount(0);
});

test("a gouvernorat hides a built-in axis for itself: a warning, then its own lines under it go", async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 2300 });
  await baseMock(page);
  let hidden = false;
  const calls: string[] = [];
  const alerts = Array.from({ length: 5 }, (_, i) => ({ id: `a${i}`, kind: "alert", text: { ar: `[SIM] تنبيه رقم ${i + 1}` }, gouvernorat_code: 61, central: false, targets: null, unit: null, starts_at: ago(10 + i), ends_at: null, created_by_name: "ليلى بن عمر", created_at: ago(10 + i), updated_by_name: null, updated_at: null, version: 1 }));
  await page.route(`${API}/**`, async (route) => {
    const request = route.request();
    const { pathname } = new URL(request.url());
    const common = commonAnswer(request.method(), pathname, route);
    if (common) return common;
    if (pathname === "/api/v1/staff/screens") return json(route, []);
    if (pathname === "/api/v1/staff/screens/kinds/alert/hide") {
      calls.push(request.method());
      hidden = request.method() === "POST";
      return route.fulfill({ status: 204 });
    }
    if (pathname === "/api/v1/staff/screens/kinds") return json(route, KINDS.map((k) => ({ ...k, hidden: hidden && k.key === "alert" })));
    if (pathname === "/api/v1/staff/screens/items") return json(route, hidden ? [] : alerts);
    if (pathname === "/api/v1/staff/fleet/vehicles") return json(route, { items: [], can_edit: false, can_set_state: true, can_maintain: false });
    if (pathname === "/api/v1/staff/inventory/units") return json(route, { items: [] });
    return json(route, { detail: "not_found" }, 404);
  });
  await signIn(page, ["ops_manager"], "سامي الفقي", { scope_level: "regional", gouvernorat_code: 61 });
  await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
  await page.goto("/fleet/screens");
  await page.getByRole("button", { name: "إدارة المحاور" }).click({ timeout: 15_000 });
  const dialog = page.locator(".inline-dialog").filter({ has: page.locator(".sb-kindsmgr") });
  const row = dialog.getByRole("listitem").filter({ hasText: "تنبيه" }).first();
  await row.getByRole("button", { name: "إخفاء عندنا" }).click();
  await expect(row.getByRole("alert")).toContainText("(5)");
  if (SHOTS) await row.screenshot({ path: `${SHOTS}/cs-24-axis-hide.png` });
  await row.getByRole("button", { name: "تأكيد الإخفاء" }).click();
  await expect.poll(() => calls).toEqual(["POST"]);
  await expect(row.getByText("مخفي عندكم")).toBeVisible();
  if (SHOTS) await row.screenshot({ path: `${SHOTS}/cs-25-axis-hidden.png` });
  await expect(page.getByRole("radio", { name: /^تنبيه/ })).toHaveCount(0);
  await row.getByRole("button", { name: "إظهار" }).click();
  await expect.poll(() => calls).toEqual(["POST", "DELETE"]);
  await expect(row.getByText("مخفي عندكم")).toHaveCount(0);
});
