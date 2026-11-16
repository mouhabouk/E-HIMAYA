/**
 * FS1 in the browser (docs/phase-fs/design-fs.md): the system administrator's «المسح الميداني» screen, its layers and
 * kinds, the map of the captures, the conflicts table, the proposal and the registering on the map. Screenshots for
 * the phase report land in test-results/phase-fs/.
 */
import { expect, test, type Page } from "@playwright/test";
import { API, baseMock, commonAnswer, json, signIn } from "./phase7Helpers";

const SHOTS = "test-results/phase-fs";
const B = "/api/v1/staff/survey";

// ┏━━ SIMULATION ━━ a survey of the blue points of Nabeul: two agents, six captures, a hospital nearby
// ┃ PRODUCTION: GET /api/v1/staff/survey answers from survey.layer, survey.point, survey.capture and survey.conflict.
// ┗━━━━━━━━━━━━━━━━
const field = (key: string, label: string, type = "text", extra: Record<string, unknown> = {}) => ({
  key,
  label,
  type,
  options: [],
  min: null,
  max: null,
  required: false,
  agent: true,
  card: true,
  ...extra,
});
const FIELDS = [
  field("name", "الاسم", "text", { required: true }),
  field("state", "الحالة", "list", { options: ["صالحة", "معطبة"] }),
  field("flow", "التدفق", "stars", { min: 1, max: 5 }),
];
const LAYER = {
  id: "L-1",
  key: "blue_points_nabeul",
  name: "[SIM] النقاط الزرقاء بنابل",
  one: "نقطة زرقاء",
  colour: "#1565C0",
  icon: "water",
  radius_m: 50,
  accuracy_m: 30,
  area: [21],
  campaign: "صيف 2026",
  fields: FIELDS,
  source_layer_key: null,
  target_layer_key: null,
  map_status: null,
  team: [{ subject: "carto-1", name: "فريق رسم الخرائط: سلمى" }],
  team_can_delete: false,
  can_delete: true,
  status: "open",
  published_version: 0,
  published_at: null,
  published_by_name: null,
  counts: { proposed: 3, approved: 1, rejected: 0, conflicts: 3, captures: 7 },
  can_manage: true,
};
const HOSPITALS = {
  ...LAYER,
  id: "L-2",
  key: "hospitals_nabeul",
  name: "[SIM] المستشفيات بنابل",
  one: "مستشفى",
  colour: "#C62828",
  icon: "hospital",
  radius_m: 40,
  team: [],
  map_status: "published",
  published_version: 2,
  published_by_name: "مدير النظام",
  source_layer_key: "hospitals",
  target_layer_key: "hospitals",
  counts: { proposed: 0, approved: 4, rejected: 0, conflicts: 0, captures: 0 },
};
const preset = (key: string, name: string, radius_m: number, builtin = true) => ({
  key,
  name,
  radius_m,
  fields: FIELDS,
  builtin,
  updated_by_name: builtin ? null : "مدير النظام",
});
const OVERVIEW = {
  layers: [LAYER, HOSPITALS],
  groups: [{ id: "g-1", name: "فريق الحمامات", agent_ids: ["a-1", "a-2"] }],
  presets: [
    preset("hotels", "النزل", 20),
    preset("schools", "المدارس", 30),
    preset("hospitals", "المستشفيات", 40),
    preset("blue_points", "النقاط الزرقاء", 50),
    preset("wells", "الآبار", 25, false),
  ],
  can_manage: true,
};

const at = (n: number, e: number): [number, number] => [36.4512 + n / 111_320, 10.7351 + e / 89_600];
function point(number: number, n: number, e: number, extra: Record<string, unknown> = {}) {
  const [lat, lon] = at(n, e);
  return {
    id: `p-${number}`,
    layer_id: "L-1",
    number,
    code: `N-${String(number).padStart(4, "0")}`,
    lat,
    lon,
    accuracy_m: 6,
    gouvernorat_code: 21,
    delegation_id: 2101,
    values: { name: `حنفية ${number}`, state: "صالحة", flow: 4 },
    origin: "field",
    feature_ref: null,
    state: "proposed",
    locked: false,
    moved_from: null,
    agents: 2,
    captures: 2,
    proposal: "confirmed",
    decided_by_name: null,
    decided_at: null,
    ...extra,
  };
}
const P1 = point(1, 0, 0, { state: "approved", proposal: "approved", decided_by_name: "مدير النظام" });
const P2 = point(2, 120, 40);
const P3 = point(3, 172, 40, { agents: 1, captures: 1, proposal: "conflict", values: { name: "حنفية السوق" } });
const P4 = point(4, -90, 160, { agents: 1, captures: 3, proposal: "conflict" });
const P5 = point(5, 40, -140, { agents: 1, captures: 1, proposal: "proposed", origin: "team", values: { name: "عين المرسى" } });
const H1 = { ...point(1, -30, 60), id: "h-1", layer_id: "L-2", code: "E-0001", origin: "existing", values: { name: "المستشفى الجهوي" } };
const capture = (id: string, p: ReturnType<typeof point>, agent: string, acc: number, dn = 0, de = 0) => {
  return {
    id,
    client_id: `c-${id}`,
    layer_id: "L-1",
    agent_name: agent,
    lat: p.lat + dn / 111_320,
    lon: p.lon + de / 89_600,
    accuracy_m: acc,
    captured_at: "2026-11-16T08:10:00Z",
    received_at: "2026-11-16T08:10:04Z",
    values: p.values,
    status: acc > 30 ? "weak" : "ok",
    weak_decision: null,
    point_id: p.id,
    point_number: p.number,
  };
};
const CAPTURES = [
  capture("k1", P1, "علي بن سالم", 5),
  capture("k2", P1, "هالة الكافي", 7, 3, -2),
  capture("k3", P2, "علي بن سالم", 6),
  capture("k4", P2, "هالة الكافي", 9, -4, 3),
  capture("k5", P3, "علي بن سالم", 48),
  capture("k6", P4, "هالة الكافي", 5),
  capture("k7", P4, "هالة الكافي", 6, 28, 10),
];
const MAP = { layer: LAYER, points: [P1, P2, P3, P4, P5], captures: CAPTURES, others: [H1] };
const conflict = (id: string, kind: string, p: unknown, other: unknown, distance: number | null, extra = {}) => ({
  id,
  key: `${kind}:${id}`,
  kind,
  layer_id: "L-1",
  point: p,
  other,
  capture: null,
  distance_m: distance,
  detail: {},
  status: "open",
  resolution: null,
  resolved_by_name: null,
  resolved_at: null,
  ...extra,
});
const CONFLICTS = {
  conflicts: [
    conflict("x1", "border", P3, P2, 52.1),
    conflict("x2", "weak", P3, null, null, { capture: CAPTURES[4] }),
    conflict("x3", "cross", P1, H1, 33.4),
    conflict("x4", "update", P2, null, null, { detail: { changes: { state: ["صالحة", "معطبة"] } } }),
  ],
  duplicates: [P4],
  counts: { border: 1, weak: 1, cross: 1, update: 1 },
};
const check = (key: string, ok: boolean, blocking: boolean, detail: Record<string, unknown>) => ({ key, ok, blocking, detail });
const CHECKS = {
  ready: false,
  checks: [
    check("conflicts", false, true, { open: 4 }),
    check("decided", false, true, { approved: 1, rejected: 0, pending: 4 }),
    check("spacing", true, true, { too_close: 0, radius_m: 50, closest_m: 52 }),
    check("area", true, true, { outside: [], area: [21] }),
    check("accuracy", false, false, { worst_m: 48, limit_m: 30, weak_accepted: 0 }),
    check("confirmation", true, false, { two_or_more: 1, approved: 1 }),
    check("fields", true, false, { missing: [] }),
    check("campaign", false, false, { status: "open" }),
    check("published_layers", true, false, { near: [] }),
  ],
};
const ASSIGNEES = [
  { id: "as-1", kind: "unit", unit_id: "u-1", label: "مركز الحمامات" },
  { id: "as-2", kind: "group", group_id: "g-1", label: "فريق الحمامات" },
  { id: "as-3", kind: "agent", agent_id: "a-3", label: "منير العياري" },
];

async function mockApi(page: Page) {
  await baseMock(page);
  await page.route(`${API}/**`, async (route) => {
    const request = route.request();
    const { pathname } = new URL(request.url());
    const method = request.method();
    if (pathname === B) return json(route, OVERVIEW);
    if (pathname === `${B}/existing`)
      return json(route, [
        { key: "beaches", name: { ar: "الشواطئ", fr: "Plages", en: "Beaches" }, colour: "#00695C", status: "published", features: 38, points: true, surveyed_by: null },
        { key: "hospitals", name: { ar: "المستشفيات", fr: "Hôpitaux", en: "Hospitals" }, colour: "#C62828", status: "published", features: 4, points: true, surveyed_by: "[SIM] المستشفيات بنابل" },
        { key: "delegations", name: { ar: "المعتمديات", fr: "Délégations", en: "Delegations" }, colour: "#37474F", status: "published", features: 264, points: false, surveyed_by: null },
      ]);
    if (pathname === `${B}/layers/L-1/map`) return json(route, MAP);
    if (pathname === `${B}/conflicts`) return json(route, CONFLICTS);
    if (pathname === `${B}/layers/L-1/check`) return json(route, CHECKS);
    if (pathname === `${B}/layers/L-1/assignees`) return json(route, ASSIGNEES);
    const common = commonAnswer(method, pathname, route);
    if (common) return common;
    return json(route, method === "GET" ? { items: [], next_cursor: null } : { detail: "not_found" }, method === "GET" ? 200 : 404);
  });
}

test.describe("FS1: the field survey of map layers", () => {
  test.use({ viewport: { width: 1280, height: 1700 } });
  test.beforeEach(async ({ page }) => {
    await mockApi(page);
    await signIn(page, ["sysadmin"], "مدير النظام");
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
  });

  test("the layers, their kinds and merge radius, and the delete that asks first", async ({ page }) => {
    await page.goto("/survey");
    await expect(page.getByRole("cell", { name: /النقاط الزرقاء بنابل/ })).toBeVisible();
    await expect(page.getByRole("cell", { name: "الآبار", exact: true })).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/fs-1-layers.png`, fullPage: true });
    await page.getByRole("button", { name: "حذف", exact: true }).first().click();
    await expect(page.getByRole("alertdialog")).toBeVisible();
    await page.getByRole("alertdialog").scrollIntoViewIfNeeded();
    await page.screenshot({ path: `${SHOTS}/fs-2-confirm-delete.png` });
  });

  test("the map of the captures and the conflicts table", async ({ page }) => {
    await page.goto("/survey");
    await page.getByRole("tab", { name: "الخريطة" }).click();
    await expect(page.locator(".survey-map")).toBeVisible();
    await page.waitForTimeout(1500);
    await page.screenshot({ path: `${SHOTS}/fs-3-map.png` });
    await page.getByRole("tab", { name: "التعارضات" }).click();
    await expect(page.getByText("على حد مسافة الدمج").first()).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/fs-4-conflicts.png`, fullPage: true });
  });

  test("the assignment, the proposal and the registering", async ({ page }) => {
    await page.goto("/survey");
    await page.getByRole("tab", { name: "التكليف" }).click();
    await expect(page.getByText("مركز الحمامات").first()).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/fs-5-assign.png`, fullPage: true });
    await page.getByRole("tab", { name: "المقترح" }).click();
    await expect(page.getByText("N-0002").first()).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/fs-6-proposal.png`, fullPage: true });
    await page.getByRole("tab", { name: "التسجيل والنشر" }).click();
    await expect(page.getByText("لا تعارض مفتوح").first()).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/fs-7-publish.png`, fullPage: true });
  });
});
