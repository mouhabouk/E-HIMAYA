/**
 * OS16 in the browser (docs/phase-os16/design-os16.md): the training page of the personnel management, the library by
 * axis with a lesson whose update waits for publishing and whose quiz is paused, the phones' sync, and the centre
 * head's board. Screenshots for the phase report land in test-results/phase-os16/.
 */
import { expect, test, type Page } from "@playwright/test";
import { API, baseMock, commonAnswer, json, signIn } from "./phase7Helpers";

const SHOTS = "test-results/phase-os16";
const T = "/api/v1/staff/training";
const AT = "2026-11-18T08:00:00Z";

// ┏━━ SIMULATION ━━ a [SIM] library of two axes, one lesson held for update, the phones of a gouvernorat
// ┃ PRODUCTION: GET /api/v1/staff/training/* answers from the training schema (topic, lesson, question, media,
// ┃ device_sync); the starter library is seeded by app.modules.training.sim.
// ┗━━━━━━━━━━━━━━━━
const META = {
  kinds: [],
  setting: {
    assign_days: 60,
    remind_days: 30,
    alert_days: 15,
    pass_pct: 80,
    max_attempts: 3,
    quiz_size: 5,
    validity_months: 24,
    campaign_repeat: 3,
    updated_by_name: null,
    updated_at: AT,
  },
  skills: [{ key: "first_aid", name: { ar: "الإسعاف الأولي", fr: "Premiers secours", en: "First aid" }, levels: 3 }],
  units: [],
  can: {
    edit: true,
    bank: true,
    upload: true,
    visibility: true,
    campaign: true,
    ai_questions: true,
    settings: true,
    assign: true,
    slots: true,
    suggestions: true,
    topics: true,
    national: true,
  },
  ai_available: true,
  tus_target: "training_media",
};

const topic = (id: string, ar: string, parent: string | null, n: Record<string, number> = {}) => ({
  id,
  key: id,
  gouvernorat_code: null,
  parent_id: parent,
  name_ar: ar,
  name_fr: null,
  name_en: null,
  summary: null,
  skill_keys: [],
  sort: 0,
  depth: parent ? 2 : 1,
  visibility: "shown",
  visibility_reason: null,
  lessons: 0,
  questions: 0,
  videos: 0,
  pdfs: 0,
  updated_at: AT,
  ...n,
});
const TOPICS = [
  topic("first_aid", "الإسعاف الأولي", null),
  topic("bleeding", "النزيف", "first_aid", { lessons: 1, questions: 3, pdfs: 1 }),
  topic("cpr", "الإنعاش القلبي الرئوي", "first_aid", { lessons: 1, questions: 3, videos: 1 }),
  topic("fire", "الحرائق", null),
  topic("ev_fire", "حريق السيارات الكهربائية", "fire", { lessons: 1, questions: 3 }),
  topic("forest_fire", "حرائق الغابات", "fire", { lessons: 1, questions: 3 }),
  topic("rescue", "الإنقاذ", null),
  topic("water", "الإنقاذ المائي", "rescue", { lessons: 1, questions: 3 }),
];

const row = (id: string, title: string, axis: string, extra: Record<string, unknown> = {}) => ({
  id,
  title,
  skill_keys: ["first_aid"],
  kind_keys: [],
  topic_ids: [axis],
  minutes: 8,
  state: "published",
  visibility: "shown",
  gouvernorat_code: null,
  questions: 3,
  pending_questions: 0,
  media: 1,
  done: 14,
  has_update: false,
  usable_questions: 3,
  quiz_short: false,
  updated_at: AT,
  ...extra,
});
const LESSONS = [
  row("l-1", "[SIM] إيقاف النزيف الخارجي", "bleeding", { has_update: true, usable_questions: 2, quiz_short: true }),
  row("l-2", "[SIM] الإنعاش القلبي الرئوي للبالغ", "cpr", { done: 22 }),
];

const question = (id: string, text: string, extra: Record<string, unknown> = {}) => ({
  id,
  gouvernorat_code: null,
  skill_keys: ["first_aid"],
  topic_ids: ["bleeding"],
  text,
  options: ["الضغط المباشر على الجرح", "انتظار وصول الإسعاف", "غسل الجرح بالماء"],
  correct: 0,
  explanation: "الضغط المباشر يوقف أغلب النزيف الخارجي.",
  ref: {},
  tags: [],
  difficulty: "easy",
  origin: "manual",
  review: "approved",
  review_reason: null,
  reviewed_by_name: null,
  active: true,
  visibility: "shown",
  version: 1,
  pending: null,
  pending_by_name: null,
  pending_at: null,
  lessons: 1,
  right_pct: 86,
  answered: 42,
  updated_at: AT,
  ...extra,
});
const QUESTIONS = [
  question("q-1", "[SIM] ما أول ما تفعله أمام نزيف خارجي غزير؟", {
    pending: { text: "[SIM] ما أول إجراء أمام نزيف خارجي غزير؟" },
    pending_by_name: "سامي العيّاري",
    pending_at: AT,
  }),
  question("q-2", "[SIM] متى تستعمل الرباط الضاغط؟"),
  question("q-3", "[SIM] كيف تضع المصاب النازف؟", { right_pct: 54 }),
];

const LESSON = {
  id: "l-1",
  gouvernorat_code: null,
  title: "[SIM] إيقاف النزيف الخارجي",
  summary: "الضغط المباشر ورفع الطرف ومتى يُستعمل الرباط.",
  skill_keys: ["first_aid"],
  min_level: 0,
  kind_keys: [],
  topic_ids: ["bleeding"],
  minutes: 8,
  paragraphs: [
    { title: "الضغط المباشر", body: "اضغط على الجرح بقطعة قماش نظيفة دون رفعها حتى يتوقف النزيف." },
    { title: "الرباط الضاغط", body: "يُستعمل حين لا يكفي الضغط المباشر، مع تسجيل ساعة وضعه." },
  ],
  media: [],
  pass_pct: null,
  quiz_size: null,
  max_attempts: null,
  validity_months: null,
  offline: true,
  state: "published",
  visibility: "shown",
  visibility_reason: null,
  version: 1,
  questions: QUESTIONS,
  pending: { summary: "الضغط المباشر ورفع الطرف، والرباط الضاغط وساعة وضعه." },
  pending_by_name: "سامي العيّاري",
  pending_at: AT,
  created_by_name: "فريق التكوين",
  published_at: AT,
  updated_at: AT,
};

const SYNC = {
  revision: 37,
  held_lessons: 1,
  held_questions: 1,
  held_media: 0,
  short_lessons: 1,
  devices: 48,
  devices_current: 44,
  devices_behind: 3,
  devices_never: 1,
  last_sync: AT,
};

const BOARD = {
  in_time_pct: 81,
  late: 4,
  open: 17,
  certs_soon: 6,
  first_try_pct: 72,
  alerts: [
    { agent_id: "a-1", agent_name: "أيمن الدريدي", unit_name: "مركز جندوبة المدينة", kind: "cert_soon", lesson_title: "[SIM] الإنعاش القلبي الرئوي للبالغ", due: "2026-12-20", detail: null },
    { agent_id: "a-2", agent_name: "هالة الكافي", unit_name: "مركز بوسالم", kind: "late", lesson_title: "[SIM] إيقاف النزيف الخارجي", due: "2026-11-10", detail: null },
  ],
  units: [
    { unit_id: "u-1", unit_name: "مركز جندوبة المدينة", gouvernorat_code: 32, agents: 28, open: 9, late: 2, done: 61, in_time_pct: 84 },
    { unit_id: "u-2", unit_name: "مركز بوسالم", gouvernorat_code: 32, agents: 20, open: 8, late: 2, done: 37, in_time_pct: 76 },
  ],
  weak: [{ question_id: "q-3", text: "[SIM] كيف تضع المصاب النازف؟", answered: 41, right_pct: 54 }],
  campaigns: [],
};

async function mockApi(page: Page) {
  await baseMock(page);
  await page.route(`${API}/**`, async (route) => {
    const request = route.request();
    const { pathname } = new URL(request.url());
    const method = request.method();
    if (pathname === `${T}/meta`) return json(route, META);
    if (pathname === `${T}/topics`) return json(route, TOPICS);
    if (pathname === `${T}/lessons`) return json(route, LESSONS);
    if (pathname === `${T}/lessons/l-1`) return json(route, LESSON);
    if (pathname === `${T}/questions`) return json(route, QUESTIONS);
    if (pathname === `${T}/media`) return json(route, []);
    if (pathname === `${T}/sync`) return json(route, SYNC);
    if (pathname === `${T}/board`) return json(route, BOARD);
    const common = commonAnswer(method, pathname, route);
    if (common) return common;
    return json(route, method === "GET" ? [] : { detail: "not_found" }, method === "GET" ? 200 : 404);
  });
}

test.describe("OS16: continuous training", () => {
  test.use({ viewport: { width: 1280, height: 1400 } });
  test.beforeEach(async ({ page }) => {
    await mockApi(page);
    await signIn(page, ["personnel_officer"], "سامي العيّاري");
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
  });

  test("the library by axis, a held update and a paused quiz", async ({ page }) => {
    await page.goto("/personnel/training");
    await page.getByRole("button", { name: /النزيف/ }).first().click();
    await expect(page.getByText("تحيين في الانتظار")).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/os16-01-library.png` });
    await page.getByRole("button", { name: "[SIM] إيقاف النزيف الخارجي" }).click();
    await expect(page.getByText(/تحيين محجوب في انتظار النشر/)).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/os16-02-held-lesson.png`, fullPage: true });
  });

  test("the question bank, the phones' sync and the centre head's board", async ({ page }) => {
    await page.goto("/personnel/training/bank");
    await expect(page.getByText("[SIM] متى تستعمل الرباط الضاغط؟")).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/os16-03-bank.png` });
    await page.goto("/personnel/training/sync");
    await expect(page.getByText("44/48")).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/os16-04-sync.png` });
    await page.goto("/personnel/training/board");
    await expect(page.getByText("أيمن الدريدي")).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/os16-05-board.png` });
  });
});
