/**
 * OS21 in the browser (docs/phase-os21/design-os21.md): the tab «التأمينات» of the programmes. The regional room of
 * Sfax lists its running securings, opens the derby with its posts, cases, the commander's signed report and the
 * timeline, then reads the closed half with its archive map; the central room chooses its gouvernorats and reads the
 * compliance of the regions. [SIM] data. Screenshots for the phase report land in test-results/phase-os21/.
 */
import { expect, test, type Page } from "@playwright/test";
import { API, baseMock, commonAnswer, json, signIn } from "./phase7Helpers";

/** The shapes of src/lib/securings.ts (not imported: that module also holds React hooks). */
type Row = Record<string, unknown>;

// ┏━━ SIMULATION ━━ [SIM] the securings of the Sfax room and of the central room
// ┃ PRODUCTION: GET /api/v1/staff/securings… answered by the API (services/api/app/modules/programmes/securings.py)
// ┃ from programme.securing and its children, within the caller's gouvernorat or the central room's selection.
// ┗━━━━━━━━━━━━━━━━

const SHOTS = "test-results/phase-os21";
const X = "/api/v1/staff/securings";
const DAY = "2026-11-20T";

const summary = (over: Row): Row => ({
  id: "s1",
  ref: "SEC-61-2026-0007",
  type_key: "presence",
  family: "presence",
  base: "presence",
  label: "حضور وقائي (تظاهرة كبرى)",
  color: "teal",
  icon: "stadium",
  level: "major",
  title: "[SIM] مقابلة النادي الصفاقسي",
  gouvernorat_code: 61,
  extra_gouvernorats: [],
  place_name: "ملعب الطيب المهيري، صفاقس",
  lat: 34.7406,
  lon: 10.7603,
  org: null,
  source: "room",
  starts_at: `${DAY}13:00:00Z`,
  ends_at: `${DAY}18:30:00Z`,
  attendance: 14500,
  commander_name: "النقيب سامي الماجري",
  status: "running",
  resources: 6,
  cases: 7,
  report_state: "signed",
  closed_at: null,
  closure_digest: null,
  closed_by_name: null,
  closed_by_number: null,
  ...over,
});

const ITEMS: Row[] = [
  summary({}),
  summary({
    id: "s2",
    ref: "SEC-61-2026-0008",
    type_key: "drill",
    family: "drill",
    base: "drill",
    label: "عملية بيضاء",
    color: "amber",
    icon: "drill",
    level: "normal",
    title: "[SIM] إخلاء المستشفى الجامعي الهادي شاكر",
    place_name: "المستشفى الجامعي الهادي شاكر",
    lat: 34.745,
    lon: 10.742,
    starts_at: "2026-11-22T08:00:00Z",
    ends_at: "2026-11-22T11:00:00Z",
    attendance: 320,
    commander_name: "الملازم أنيس الطرابلسي",
    status: "planned",
    resources: 4,
    cases: 0,
    report_state: null,
  }),
  summary({
    id: "s3",
    ref: "SEC-61-2026-0009",
    type_key: "seminar",
    family: "seminar",
    base: "seminar",
    label: "ندوة تحسيسية",
    color: "purple",
    icon: "school",
    level: "normal",
    title: "[SIM] ندوة الوقاية من الحرائق المنزلية",
    place_name: "دار الثقافة صفاقس الجديدة",
    lat: 34.732,
    lon: 10.75,
    starts_at: "2026-11-24T09:00:00Z",
    ends_at: "2026-11-24T12:00:00Z",
    attendance: 120,
    commander_name: null,
    status: "planned",
    resources: 2,
    cases: 0,
    report_state: null,
  }),
];

const LIST: Row = {
  items: ITEMS,
  types: [
    { id: "t1", key: "presence", base: "presence", family: "presence", builtin: true, names: ["حضور وقائي", "Présence préventive", "Preventive presence"], color: "teal", icon: "stadium", fields: [], secret: false, active: true, gouvernorat_code: null },
    { id: "t2", key: "drill", base: "drill", family: "drill", builtin: true, names: ["عملية بيضاء", "Exercice", "Drill"], color: "amber", icon: "drill", fields: [], secret: false, active: true, gouvernorat_code: null },
    { id: "t3", key: "seminar", base: "seminar", family: "seminar", builtin: true, names: ["ندوة تحسيسية", "Séminaire de sensibilisation", "Awareness seminar"], color: "purple", icon: "school", fields: [], secret: false, active: true, gouvernorat_code: null },
  ],
  can_create: true,
  can_types: true,
  scope: { national: false, gouvernorats: [61], granted: [] },
};

const res = (id: string, kind: "agent" | "vehicle", label: string, post: string, arrived: string | null, away = false) => ({
  id,
  kind,
  ref_id: `ref-${id}`,
  label,
  post,
  starts_at: `${DAY}12:30:00Z`,
  ends_at: `${DAY}19:00:00Z`,
  arrived_at: arrived ? `${DAY}${arrived}:00Z` : null,
  away,
  away_count: away ? 1 : 0,
  lat: null,
  lon: null,
  position_at: null,
});

const DETAIL: Row = {
  ...summary({}),
  description: "أربعة مداخل، مركز إسعاف عند الباب الرئيسي، نقطة تجمّع في الموقف الشرقي. ممرّ الإخلاء عبر شارع 5 أوت.",
  fields: {},
  level_reasons: ["attendance", "broadcast", "risk"],
  level_note: "أكثر من 14 ألف متفرج، نقل تلفزي مباشر، سوابق تدافع",
  level_by_name: "منير الحاج",
  level_at: `${DAY}09:10:00Z`,
  case_threshold: 10,
  commander_subject: "sub-sami",
  resource_list: [
    res("r1", "vehicle", "VSAV-12 إسعاف", "الباب الرئيسي", "12:41"),
    res("r2", "vehicle", "FPT-07 إطفاء", "الموقف الشرقي", "12:47"),
    res("r3", "vehicle", "VSAV-15 إسعاف", "المدارج الجنوبية", "12:55", true),
    res("r4", "agent", "العريف وليد الشابي", "الباب الرئيسي", "12:40"),
    res("r5", "agent", "الحماية ياسين المرزوقي", "المدارج الجنوبية", "12:52"),
    res("r6", "agent", "الحماية حمزة الفرجاني", "الباب 3", null),
  ],
  documents: [
    { id: "d1", name: "مخطط الملعب والمداخل.pdf", content_type: "application/pdf", size: 412_000, digest: "a1".repeat(32), visibility: "commander", created_by_name: "منير الحاج", created_at: `${DAY}08:00:00Z` },
    { id: "d2", name: "مراسلة الوالي.pdf", content_type: "application/pdf", size: 96_000, digest: "b2".repeat(32), visibility: "room", created_by_name: "منير الحاج", created_at: `${DAY}08:05:00Z` },
  ],
  case_list: [
    { id: "c1", at: `${DAY}14:05:00Z`, kind: "malaise", severity: 1, count: 2, post: "الباب الرئيسي", note: null, outcome: "treated", incident_id: null, author_name: "سامي الماجري" },
    { id: "c2", at: `${DAY}14:40:00Z`, kind: "fall", severity: 2, count: 1, post: "المدارج الجنوبية", note: "سقوط من الدرج", outcome: "treated", incident_id: null, author_name: "سامي الماجري" },
    { id: "c3", at: `${DAY}15:20:00Z`, kind: "crush", severity: 3, count: 3, post: "الباب 3", note: "تدافع عند الخروج بين الشوطين", outcome: "evacuated", incident_id: "i-9", author_name: "سامي الماجري" },
    { id: "c4", at: `${DAY}16:02:00Z`, kind: "lost_child", severity: 1, count: 1, post: "الموقف الشرقي", note: "سُلّم إلى أبيه", outcome: "treated", incident_id: null, author_name: "سامي الماجري" },
  ],
  log: [
    { id: "g1", at: `${DAY}12:41:00Z`, kind: "arrival", text: "VSAV-12 إسعاف", resource_id: "r1", figure: null, source: "commander", author_name: "سامي الماجري" },
    { id: "g2", at: `${DAY}13:30:00Z`, kind: "attendance", text: null, resource_id: null, figure: 14500, source: "commander", author_name: "سامي الماجري" },
    { id: "g3", at: `${DAY}15:20:00Z`, kind: "incident", text: "تدافع عند الباب 3", resource_id: null, figure: null, source: "commander", author_name: "سامي الماجري" },
    { id: "g4", at: `${DAY}15:22:00Z`, kind: "alert", text: "نمط إصابات جماعية: 3 حالات تدافع في 10 دقائق", resource_id: null, figure: null, source: "system", author_name: null },
    { id: "g5", at: `${DAY}15:24:00Z`, kind: "support", text: "طلب سيارة إسعاف إضافية للباب 3", resource_id: null, figure: null, source: "commander", author_name: "سامي الماجري" },
    { id: "g6", at: `${DAY}16:30:00Z`, kind: "par", text: "الكل حاضر", resource_id: null, figure: null, source: "commander", author_name: "سامي الماجري" },
  ],
  report: {
    state: "signed",
    narrative: "مرّت المقابلة في ظروف عادية إجمالا. تدافع محدود عند الباب 3 بين الشوطين، أُجلي ثلاثة مصابين إلى المستشفى الجامعي.",
    difficulties: "الباب 3 ضيّق ولا يكفي لخروج الجمهور.",
    recommendations: "فتح الباب 4 بين الشوطين وإضافة عونين عند الباب 3.",
    attendance: 14500,
    photos: 3,
    signed_at: `${DAY}18:50:00Z`,
    signed_by_name: "سامي الماجري",
    digest: "c3".repeat(32),
    returned_note: null,
    reviewed_at: null,
    reviewed_by_name: null,
  },
  lessons: [
    { id: "l1", securing_id: "s1", kind: "worked", text: "[SIM] انتشار الأعوان قبل فتح الأبواب بساعة", owner: null, due_on: null, status: "open", proof: null, overdue: false, created_by_name: "منير الحاج", updated_at: `${DAY}19:00:00Z` },
    { id: "l2", securing_id: "s1", kind: "recommendation", text: "[SIM] تركيز نقطة إسعاف قارة عند الباب 4", owner: "الإدارة الجهوية", due_on: "2026-12-15", status: "in_progress", proof: null, overdue: false, created_by_name: "منير الحاج", updated_at: `${DAY}19:05:00Z` },
    { id: "l3", securing_id: "s1", kind: "recommendation", text: "[SIM] لافتات الإخلاء بالمدرج الشمالي", owner: "إدارة الملعب", due_on: "2026-11-01", status: "open", proof: null, overdue: true, created_by_name: "منير الحاج", updated_at: `${DAY}19:06:00Z` },
  ],
  cancel_reason: null,
  pending_reason: null,
  pending_count: 0,
  can: { edit: true, upgrade: true, close: true, review: true, lessons: true },
};

const SUGGESTION: Row = {
  agents: 48,
  ambulances: 4,
  fire_vehicles: 1,
  first_aid_posts: 2,
  basis: "14500 متفرج، تظاهرة كبرى",
  simulated: true,
  similar_lessons: [],
};

const CLOSED: Row[] = [
  summary({ id: "k1", ref: "SEC-61-2026-0002", title: "[SIM] معرض صفاقس الدولي", place_name: "معرض صفاقس", lat: 34.728, lon: 10.749, status: "closed", report_state: "approved", closed_at: "2026-11-02T20:00:00Z", closed_by_name: "[SIM] منير الصفاقسي", closed_by_number: "61-4417", closure_digest: "d4".repeat(32), starts_at: "2026-10-25T09:00:00Z", ends_at: "2026-11-02T19:00:00Z" }),
  summary({ id: "k2", ref: "SEC-61-2026-0004", type_key: "drill", family: "drill", base: "drill", label: "عملية بيضاء", color: "amber", level: "normal", title: "[SIM] إخلاء ميناء صفاقس", place_name: "ميناء صفاقس التجاري", lat: 34.722, lon: 10.778, status: "closed", report_state: "approved", closed_at: "2026-11-10T12:00:00Z", closed_by_name: "[SIM] سلوى بن علي", closed_by_number: "61-3920", closure_digest: "e5".repeat(32), starts_at: "2026-11-10T08:00:00Z", ends_at: "2026-11-10T11:00:00Z" }),
  summary({ id: "k3", ref: "SEC-61-2026-0005", title: "[SIM] مهرجان سيدي منصور", place_name: "شاطئ سيدي منصور", lat: 34.83, lon: 10.875, status: "closed", report_state: "approved", closed_at: "2026-08-15T23:30:00Z", closed_by_name: "[SIM] منير الصفاقسي", closed_by_number: "61-4417", closure_digest: "f6".repeat(32), starts_at: "2026-08-15T17:00:00Z", ends_at: "2026-08-15T23:00:00Z" }),
];

const NATIONAL: Row = {
  scope: { national: true, gouvernorats: [11, 61], granted: [] },
  major_running: [summary({}), summary({ id: "n2", ref: "SEC-11-2026-0031", gouvernorat_code: 11, title: "[SIM] مقابلة الدربي بملعب رادس", place_name: "الملعب الأولمبي برادس", attendance: 52000, commander_name: "الرائد كريم بن علي" })],
  running: 5,
  planned: 12,
  compliance: [
    { gouvernorat_code: 11, securings: 9, major: 2, resources: 64, on_post: 58, on_time_pct: 92, staying_pct: 97, reports_on_time_pct: 88, par_checks: 14, late: 1, away_now: 2 },
    { gouvernorat_code: 61, securings: 6, major: 1, resources: 31, on_post: 28, on_time_pct: 84, staying_pct: 93, reports_on_time_pct: 100, par_checks: 7, late: 2, away_now: 1 },
  ],
};

async function mockApi(page: Page) {
  const m = await baseMock(page);
  await page.route(`${API}/**`, async (route) => {
    const request = route.request();
    const { pathname, searchParams } = new URL(request.url());
    const method = request.method();
    const common = commonAnswer(method, pathname, route);
    if (common) return common;
    if (method === "GET" && pathname === X) return json(route, searchParams.get("half") === "closed" ? { ...LIST, items: CLOSED } : LIST);
    if (method === "GET" && pathname === `${X}/closed`) return json(route, CLOSED);
    if (method === "GET" && pathname === `${X}/national`) return json(route, NATIONAL);
    if (method === "GET" && pathname === `${X}/disclosures`) return json(route, []);
    if (method === "GET" && pathname === `${X}/s1`) return json(route, DETAIL);
    if (method === "GET" && pathname === `${X}/s1/suggestion`) return json(route, SUGGESTION);
    if (method === "GET") return json(route, { items: [], next_cursor: null });
    m.unexpected.push(`${method} ${pathname}`);
    return json(route, { detail: "not_found" }, 404);
  });
  return m;
}

test.describe("OS21: the securings of the programmes", () => {
  test.use({ viewport: { width: 1440, height: 2300 } });

  test("the Sfax room lists, opens a securing and reads its archive", async ({ page }) => {
    const m = await mockApi(page);
    await signIn(page, ["ops_manager"], "منير الحاج", { scope_level: "regional", gouvernorat_code: 61 });
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
    await page.goto("/programmes/securings");
    const tab = page.locator(".securings-tab");
    await expect(tab.getByText("[SIM] مقابلة النادي الصفاقسي")).toBeVisible();
    await expect(tab.getByText("حضور وقائي (تظاهرة كبرى)").first()).toBeVisible();
    await page.locator("main").screenshot({ path: `${SHOTS}/os21-01-current.png` });

    await tab.getByText("[SIM] مقابلة النادي الصفاقسي").click();
    const detail = page.locator(".securing-detail");
    await expect(detail.getByText("VSAV-12 إسعاف").first()).toBeVisible();
    await expect(detail.getByText("فتح الباب 4 بين الشوطين", { exact: false })).toBeVisible();
    await page.locator("main").screenshot({ path: `${SHOTS}/os21-02-securing.png` });

    // Closing over recommendations not done (Yamen 2026-11-19): listed, and the room agent's reason is required.
    await detail.getByRole("button", { name: "غلق بتقرير" }).click();
    const head = page.locator(".securing-head");
    await expect(head.getByText("توصيات غير منجزة (2)")).toBeVisible();
    await head.getByLabel("حوصلة القاعة").fill("[SIM] مرّت المقابلة دون حوادث كبرى، حالتا توعّك عولجتا بعين المكان.");
    await expect(head.getByRole("button", { name: "غلق التأمين" })).toBeDisabled();
    await head.getByLabel("تعليل الغلق مع توصيات غير منجزة").fill("[SIM] التوصيتان تتابعهما الإدارة الجهوية مع إدارة الملعب قبل المقابلة القادمة.");
    await expect(head.getByRole("button", { name: "غلق التأمين" })).toBeEnabled();
    await head.screenshot({ path: `${SHOTS}/os21-07-close-pending.png` });

    await detail.getByRole("button", { name: "العودة إلى القائمة" }).first().click();
    await page.locator(".securings-tab").getByRole("tab").nth(1).click();
    await expect(page.locator(".securings-tab").getByText("[SIM] معرض صفاقس الدولي").first()).toBeVisible();
    await expect(page.locator(".securings-tab").getByText("61-3920")).toBeVisible();
    await page.waitForTimeout(1500);
    await page.locator("main").screenshot({ path: `${SHOTS}/os21-03-closed.png` });
    expect(m.unexpected).toEqual([]);
  });

  test("the central room chooses its gouvernorats and reads the compliance", async ({ page }) => {
    const m = await mockApi(page);
    await signIn(page, ["ops_manager"], "غرفة العمليات المركزية");
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
    await page.goto("/programmes/securings");
    const tabs = page.locator(".securings-tab").getByRole("tab");
    await expect(tabs).toHaveCount(3);
    await tabs.nth(2).click();
    const central = page.locator(".securing-central");
    await expect(central.getByText("[SIM] مقابلة الدربي بملعب رادس")).toBeVisible();
    await page.locator("main").screenshot({ path: `${SHOTS}/os21-04-central.png` });
    expect(m.unexpected).toEqual([]);
  });
  test("a resource added in Sfax reaches the central room by itself (data sync)", async ({ page }) => {
    const m = await mockApi(page);
    // The Sfax derby is programmed with 2 agents and 2 vehicles, then the room adds a third agent.
    let resources = 4;
    const national = () => ({
      ...NATIONAL,
      major_running: [summary({ resources }), ...(NATIONAL.major_running as Row[]).slice(1)],
    });
    await page.route(`${API}${X}/national`, (route) => json(route, national()));
    await signIn(page, ["ops_manager"], "غرفة العمليات المركزية");
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
    await page.goto("/programmes/securings");
    await page.locator(".securings-tab").getByRole("tab").nth(2).click();
    const row = page.locator(".securing-central tr", { hasText: "[SIM] مقابلة النادي الصفاقسي" });
    await expect(row.getByRole("cell", { name: "4", exact: true })).toBeVisible();
    await row.screenshot({ path: `${SHOTS}/os21-05-sync-before.png` });

    resources = 5;
    await expect.poll(() => m.live !== null).toBe(true);
    m.live?.send(
      JSON.stringify({
        type: "data.changed",
        gouvernorat_codes: [61],
        items: [
          {
            source: "journal",
            seq: 9001,
            kind: "securing",
            id: "s1",
            op: "I",
            layer: null,
            gouvernorat_code: null,
            at: new Date().toISOString(),
            by: "منير الحاج",
            fields: [],
          },
        ],
      }),
    );
    // No reload and no click: the line reads 5 on its own.
    await expect(row.getByRole("cell", { name: "5", exact: true })).toBeVisible();
    await row.screenshot({ path: `${SHOTS}/os21-06-sync-after.png` });
    expect(m.unexpected).toEqual([]);
  });
});
