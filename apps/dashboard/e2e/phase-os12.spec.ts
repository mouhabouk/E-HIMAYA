/**
 * OS12 in the browser (docs/phase-os12/design-os12.md): the activity sheets of the units in the crisis axis's own tab
 * «سجلات نشاط الوحدات», one sheet opened, and the single file for the official report. [SIM] data: the forest fire of
 * Jebel Beni Mtir, Ain Draham. Screenshots for the phase report land in test-results/phase-os12/.
 */
import { expect, test, type Page } from "@playwright/test";
import type { UnitLogLine, UnitLogSheet, UnitLogSummary } from "../src/lib/unitLog";
import { NABEUL_AXIS, NABEUL_DETAIL } from "../src/test/crisisData";
import { API, baseMock, commonAnswer, json, signIn } from "./phase7Helpers";

const SHOTS = "test-results/phase-os12";
const C = "/api/v1/staff/crisis";
const DAY = "2026-11-16T";
const TITLE = "[SIM] حريق غابة جبل بني مطير";

const summary = (unit: string, n: number, state: UnitLogSummary["state"], leader: string, vehicles: string[]): UnitLogSummary => ({
  incident_id: "i-1",
  incident_title: TITLE,
  unit_id: `u-${n}`,
  unit,
  leader,
  vehicles,
  people: 2 + n,
  lines: 6 + n * 2,
  state,
  since: `${DAY}09:${10 + n}:00Z`,
  until: state === "draft" ? null : `${DAY}16:${10 + n}:00Z`,
  confirmed_at: state === "confirmed" ? `${DAY}17:05:00Z` : null,
  reminded_at: null,
  assignment_id: `a-${n}`,
  assignment_ids: [`a-${n}`],
});
const ITEMS = [
  summary("وحدة عين دراهم", 1, "confirmed", "النقيب سامي الماجري", ["FPT-12", "CCF-04"]),
  summary("وحدة طبرقة", 2, "review", "الملازم أنيس الطرابلسي", ["CCF-07"]),
  summary("وحدة جندوبة", 3, "review", "الملازم منير الحاج", ["FPT-21"]),
  summary("وحدة بوسالم", 4, "draft", "الوكيل هشام العياري", ["VSAV-09"]),
];

const line = (key: string, at: string, source: UnitLogLine["source"], text: string, extra: Partial<UnitLogLine> = {}): UnitLogLine => ({
  key,
  at: `${DAY}${at}:00Z`,
  source,
  text,
  kind: null,
  corrects: null,
  about: [],
  author: null,
  after_confirm: false,
  ...extra,
});
const SHEET: UnitLogSheet = {
  incident_id: "i-1",
  incident_title: TITLE,
  incident_number: "INC-2026-0412",
  place: "عين دراهم، جندوبة",
  axis_id: "ax-nabeul",
  axis_name: "حرائق الشمال الغربي",
  unit_id: "u-2",
  unit: "وحدة طبرقة",
  leader: "الملازم أنيس الطرابلسي",
  since: `${DAY}09:12:00Z`,
  until: `${DAY}16:12:00Z`,
  people: [
    { name: "أنيس الطرابلسي", rank: "ملازم", function: "قائد الفريق", vehicle: "CCF-07", since: null, until: null },
    { name: "وليد الشابي", rank: "عريف أول", function: "سائق", vehicle: "CCF-07", since: null, until: null },
    { name: "حمزة الفرجاني", rank: "حماية", function: "رجل إطفاء", vehicle: "CCF-07", since: null, until: null },
    { name: "ياسين المرزوقي", rank: "حماية", function: "رجل إطفاء", vehicle: "CCF-07", since: null, until: null },
  ],
  vehicles: [
    {
      assignment_id: "a-2",
      label: "CCF-07",
      kind: "forest_engine",
      kind_label: "شاحنة إطفاء غابات",
      status: "released",
      since: `${DAY}09:12:00Z`,
      until: `${DAY}16:12:00Z`,
      distance_km: 64,
      used: ["ماء 12000 ل", "مادة رغوية 40 ل", "خرطوم 45 مم"],
    },
  ],
  lines: [
    line("v1", "09:12", "vehicle", "أمر المهمة"),
    line("v2", "09:14", "vehicle", "اطّلع القائد على المهمة"),
    line("v3", "09:16", "vehicle", "في الطريق"),
    line("v4", "10:01", "vehicle", "في المكان"),
    line("s1", "10:20", "sitrep", "تقرير الوضع: حريق غابة، الخطورة عالية، طلب تعزيز بآليتين"),
    line("p1", "11:05", "par", "التفقّد PAR: الكل حاضر (4 أعوان)"),
    line("l1", "12:30", "leader", "تزوّد بالماء من نقطة سد بربرة", { kind: "water_fuel", about: ["CCF-07"], author: "أنيس الطرابلسي" }),
    line("m1", "13:40", "mission", "ملاحظة القاعة: تحويل الفريق إلى الواجهة الجنوبية"),
    line("l2", "14:10", "leader", "الساعة الصحيحة 10:35، أُرسل التقرير بعد عودة الشبكة", { kind: "correction", corrects: "s1", author: "أنيس الطرابلسي" }),
    line("l3", "14:50", "leader", "التواء كاحل العون حمزة الفرجاني، نُقل إلى نقطة الإسعاف", { kind: "injury", about: ["حمزة الفرجاني"], author: "أنيس الطرابلسي" }),
    line("v5", "15:40", "vehicle", "غادرت المكان"),
    line("v6", "16:12", "vehicle", "أُخلي سبيلها"),
  ],
  state: "review",
  confirmation: null,
  reminded_at: null,
  addenda: [],
  can_add: false,
  can_confirm: false,
};

async function mockApi(page: Page) {
  const m = await baseMock(page);
  await page.route(`${API}/**`, async (route) => {
    const request = route.request();
    const { pathname } = new URL(request.url());
    const method = request.method();
    const common = commonAnswer(method, pathname, route);
    if (common) return common;
    if (pathname === `${C}/boundaries`) return json(route, { type: "FeatureCollection", features: [] });
    if (pathname === `${C}/axes`) return json(route, { items: [NABEUL_AXIS] });
    if (pathname === `${C}/axes/ax-nabeul`) return json(route, NABEUL_DETAIL);
    if (pathname === `${C}/axes/ax-nabeul/exposure`) return json(route, { estimate: null, default_ring_m: 1000, rings: [0, 1000], can_compute: true, has_area: true });
    if (pathname === `${C}/axes/ax-nabeul/unit-logs`) return json(route, ITEMS);
    if (pathname === "/api/v1/staff/incidents/i-1/unit-logs/u-2") return json(route, SHEET);
    if (pathname === `${C}/axes/ax-nabeul/unit-logs/print`) return route.fulfill({ status: 200, contentType: "application/pdf", body: "%PDF-1.7", headers: { "Content-Disposition": 'attachment; filename="unit-logs.pdf"' } });
    if (method === "GET") return json(route, { items: [], next_cursor: null });
    m.unexpected.push(`${method} ${pathname}`);
    return json(route, { detail: "not_found" }, 404);
  });
  return m;
}

test.describe("OS12: the unit activity logs of a crisis axis", () => {
  test.use({ viewport: { width: 1440, height: 1300 } });

  test("the room counts the sheets, opens one and prints the single file", async ({ page }) => {
    const m = await mockApi(page);
    await signIn(page, ["ops_manager"], "Sami Operator", { scope_level: "regional", gouvernorat_code: 21 });
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
    await page.goto("/axes/ax-nabeul?tab=unit_logs");
    await expect(page.getByRole("tab", { name: "سجلات نشاط الوحدات" })).toBeVisible();
    await page.locator(".ops-bottom__body").evaluate((el) => {
      el.style.height = "auto";
      el.style.overflow = "visible";
    });
    await page.locator(".ops-room").evaluate((el) => {
      el.style.overflow = "visible";
      el.style.height = "auto";
    });
    const tab = page.locator(".ulog-axis");
    await expect(tab.getByText("وحدة طبرقة")).toBeVisible();
    await tab.scrollIntoViewIfNeeded();
    await tab.screenshot({ path: `${SHOTS}/os12-axis-tab.png` });

    await tab.getByRole("button", { name: "فتح ورقة وحدة طبرقة" }).click();
    const sheet = page.getByRole("article", { name: "سجل نشاط الوحدة: وحدة طبرقة" });
    await expect(sheet.getByText("ياسين المرزوقي")).toBeVisible();
    await expect(sheet.locator(".ulog__line--correction")).toContainText("الساعة الصحيحة 10:35");
    await sheet.screenshot({ path: `${SHOTS}/os12-sheet.png` });

    const download = page.waitForRequest((r) => r.url().includes("/axes/ax-nabeul/unit-logs/print"));
    await tab.getByRole("button", { name: "طباعة الملف الموحّد" }).click();
    await download;
    expect(m.unexpected).toEqual([]);
  });
});
