/**
 * OS4 in the browser (docs/phase-os4/design-os4.md): the tab «التبادل والحضور» of the programmes (the requests the head
 * of the room approves, the named crew of each duty and its attendance, the rules of the gouvernorat and the counts by
 * station), the named crew inside an activity, and «who was on the vehicle» in the fleet's log. Screenshots for the
 * phase report land in test-results/phase-os4/.
 */
import { expect, test, type Page } from "@playwright/test";
import { SCHEDULE_OPTIONS, SCHEDULE_PROGRESS, SCHEDULE_SETTINGS, SCHEDULE_SLOT, SCHEDULE_TEMPLATES } from "../src/test/scheduleData";
import { API, baseMock, commonAnswer, json, signIn } from "./phase7Helpers";

const SHOTS = "test-results/phase-os4";
const X = "/api/v1/staff/schedule/exchange";
const G = 21;

// ┏━━ SIMULATION ━━ a station of a gouvernorat, its two duties of the day, the swaps and open shifts under way
// ┃ PRODUCTION: GET /api/v1/staff/schedule/exchange answers from sched.duty_slot, sched.exchange and sched.attendance.
// ┗━━━━━━━━━━━━━━━━
const agent = (id: string, name: string, skills: string[] = []) => ({
  id,
  name,
  matricule: `M-${id}`,
  unit_id: "u-1",
  skills,
});
const ALI = agent("a-1", "علي بن سالم", ["leader"]);
const SAMI = agent("a-2", "سامي الطرابلسي", ["driver"]);
const HALA = agent("a-3", "هالة الكافي", ["medic"]);
const MOUNIR = agent("a-4", "منير العياري", ["medic"]);
const NOUR = agent("a-5", "نور الهدى الماجري", ["driver"]);

const day = "2026-11-16";
const att = (state: string, by: string | null = null, at: string | null = null) => ({
  state,
  method: by ? "code" : null,
  checked_at: at,
  by_name: by,
  late_alerted_at: state === "late" ? "2026-11-16T07:16:00Z" : null,
});
function slot(id: string, position: number, post: string, who: ReturnType<typeof agent> | null, extra: Record<string, unknown> = {}) {
  return {
    id,
    position,
    post,
    skill_key: null,
    skill_name: null,
    resource_id: "v-12",
    resource_label: "إسعاف 12",
    agent: who,
    planned_agent: who,
    changed_kind: null,
    changed_by_name: null,
    changed_at: null,
    attendance: null,
    live_request: null,
    ...extra,
  };
}
const DUTIES = [
  {
    item_id: "i-1",
    period_id: "p-1",
    period_status: "approved",
    title: "مناوبة الإسعاف النهارية",
    on_date: day,
    starts_at: "2026-11-16T07:00:00Z",
    ends_at: "2026-11-16T19:00:00Z",
    unit_id: "u-1",
    unit_name: "مركز نابل",
    slots: [
      slot("s-1", 0, "leader", ALI, { attendance: att("present", "علي بن سالم", "2026-11-16T06:54:00Z") }),
      slot("s-2", 1, "driver", NOUR, {
        planned_agent: SAMI,
        changed_kind: "swap",
        changed_by_name: "رئيس القاعة",
        changed_at: "2026-11-15T15:10:00Z",
        attendance: att("late_in", "نور الهدى الماجري", "2026-11-16T07:18:00Z"),
      }),
      slot("s-3", 2, "medic", HALA, { attendance: att("late") }),
    ],
  },
  {
    item_id: "i-2",
    period_id: "p-1",
    period_status: "approved",
    title: "مناوبة الإسعاف الليلية",
    on_date: day,
    starts_at: "2026-11-16T19:00:00Z",
    ends_at: "2026-11-17T07:00:00Z",
    unit_id: "u-1",
    unit_name: "مركز نابل",
    slots: [
      slot("s-4", 0, "leader", MOUNIR, { attendance: att("upcoming") }),
      slot("s-5", 1, "driver", null, { live_request: "x-3" }),
      slot("s-6", 2, "medic", HALA, { attendance: att("upcoming"), live_request: "x-1" }),
    ],
  },
];
function request(id: string, kind: "swap" | "open", status: string, extra: Record<string, unknown>) {
  return {
    id,
    kind,
    status,
    gouvernorat_code: G,
    slot_id: "s-6",
    item_id: "i-2",
    post: "medic",
    skill_key: null,
    resource_label: "إسعاف 12",
    unit_name: "مركز نابل",
    starts_at: "2026-11-16T19:00:00Z",
    ends_at: "2026-11-17T07:00:00Z",
    from_agent: null,
    to_agent: null,
    any_agent: false,
    reason: "",
    asked_by_name: null,
    asked_at: "2026-11-15T09:00:00Z",
    accepted_at: null,
    decided_by_name: null,
    decided_at: null,
    decision_reason: null,
    widened_at: null,
    reasons: [],
    signups: [],
    proposed: null,
    ...extra,
  };
}
const REQUESTS = [
  request("x-1", "swap", "accepted", {
    from_agent: HALA,
    to_agent: MOUNIR,
    reason: "موعد طبي",
    asked_by_name: "هالة الكافي",
    accepted_at: "2026-11-15T11:30:00Z",
  }),
  request("x-3", "open", "open", {
    slot_id: "s-5",
    post: "driver",
    reason: "إجازة مرض",
    asked_by_name: "رئيس القاعة",
    signups: [
      { agent: SAMI, signed_at: "2026-11-15T12:05:00Z", reasons: [], proposed: true },
      { agent: NOUR, signed_at: "2026-11-15T12:40:00Z", reasons: ["rest_too_short"], proposed: false },
    ],
    proposed: "a-2",
  }),
  request("x-2", "swap", "asked", {
    slot_id: "s-1",
    item_id: "i-1",
    post: "leader",
    from_agent: ALI,
    any_agent: true,
    reason: "",
    asked_by_name: "علي بن سالم",
    starts_at: "2026-11-19T07:00:00Z",
    ends_at: "2026-11-19T19:00:00Z",
  }),
];
const RULES = {
  approval: "room_chief",
  min_rest_h: 24,
  max_swaps_month: 2,
  notice_h: 12,
  volunteers_fill: false,
  widen_after_min: 120,
  checkin_method: "code_or_place",
  checkin_radius_m: 300,
  late_after_min: 15,
  absent_after_min: 60,
  gouvernorat_code: G,
  simulated: true,
  updated_by_name: null,
  updated_at: null,
  can_edit: true,
};
const OVERVIEW = {
  gouvernorat_code: G,
  rules: RULES,
  requests: REQUESTS,
  duties: DUTIES,
  counts: { to_approve: 2, open: 1, waiting: 1, approved_month: 13 },
  can_approve: true,
  can_post: true,
  can_crew: true,
  can_mark: true,
};
const STATS = {
  gouvernorat_code: G,
  month: "2026-11",
  rows: [
    { unit_id: "u-1", unit_name: "مركز نابل", posts_due: 186, confirmed: 179, late: 6, swaps: 9, open_shifts: 3, filled_minutes_avg: 47 },
    { unit_id: "u-2", unit_name: "مركز الحمامات", posts_due: 124, confirmed: 121, late: 2, swaps: 4, open_shifts: 1, filled_minutes_avg: 95 },
  ],
};
const CREW_LOG = {
  on_date: "2026-11-12",
  resource_id: "v-12",
  resource_label: "إسعاف 12",
  agent: null,
  duties: [{ ...DUTIES[0], on_date: "2026-11-12", starts_at: "2026-11-12T07:00:00Z", ends_at: "2026-11-12T19:00:00Z" }],
  shifts: [
    { leader_name: "علي بن سالم", crew: ["نور الهدى الماجري", "هالة الكافي"], started_at: "2026-11-12T06:58:00Z", ended_at: "2026-11-12T19:04:00Z" },
  ],
  missions: [
    { assignment_id: "as-1", incident_id: "in-1", reference: "حادث مرور، الطريق 27", category: "traffic_accident", created_at: "2026-11-12T10:41:00Z" },
    { assignment_id: "as-2", incident_id: "in-2", reference: "إغماء في السوق", category: "medical", created_at: "2026-11-12T15:20:00Z" },
  ],
  requests: [],
};
const VEHICLES = [
  {
    id: "v-12",
    unit_id: "u-1",
    unit_name: "مركز نابل",
    gouvernorat_code: G,
    category_key: "ambulance",
    kind: "ambulance",
    label: "إسعاف 12",
    code: "NB-12",
    specs: {},
    state: "ready",
    year: 2021,
    notes: null,
    plate: "212 تونس 4410",
    odometer_km: 88100,
    version: 1,
    updated_at: "2026-11-15T07:00:00Z",
  },
];

async function mockApi(page: Page) {
  await baseMock(page);
  await page.route(`${API}/**`, async (route) => {
    const request = route.request();
    const { pathname } = new URL(request.url());
    const method = request.method();
    if (pathname === X) return json(route, OVERVIEW);
    if (pathname === `${X}/stats`) return json(route, STATS);
    if (pathname === `${X}/crew-log`) return json(route, CREW_LOG);
    if (pathname === `${X}/agents`) return json(route, [ALI, SAMI, HALA, MOUNIR, NOUR]);
    if (pathname.startsWith(`${X}/station-code/`))
      return json(route, {
        unit_id: "u-1",
        unit_name: "مركز نابل",
        on_date: day,
        code: "4821",
        qr_svg: "data:image/svg+xml;charset=utf-8,%3Csvg%20xmlns%3D%27http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%27%20width%3D%27126%27%20height%3D%27126%27%20class%3D%27segno%27%3E%3Cpath%20transform%3D%27scale%286%29%27%20class%3D%27qrline%27%20stroke%3D%27%23000%27%20d%3D%27M2%202.5h7m1%200h1m1%200h1m1%200h1m1%200h1m1%200h1m-17%201h1m5%200h1m4%200h4m-15%201h1m1%200h3m1%200h1m2%200h3m3%200h2m-17%201h1m1%200h3m1%200h1m4%200h1m-12%201h1m1%200h3m1%200h1m1%200h3m1%200h2m1%200h2m-17%201h1m5%200h1m8%200h1m-16%201h7m2%200h4m1%200h1m-3%201h3m1%200h1m-17%201h1m1%200h1m2%200h1m1%200h1m1%200h2m2%200h1m-11%201h1m3%200h1m2%200h2m2%200h1m-15%201h2m1%200h3m1%200h4m1%200h1m2%200h2m-16%201h3m1%200h2m3%200h1m3%200h2m-16%201h1m1%200h1m3%200h1m4%200h4m1%200h1m-16%201h1m1%200h1m1%200h1m1%200h2m1%200h1m3%200h1m-15%201h2m1%200h2m3%200h2m1%200h1m1%200h1m1%200h2m-16%201h3m1%200h1m5%200h2m1%200h3m-17%201h3m3%200h3m2%200h6%27%2F%3E%3C%2Fsvg%3E",
      });
    if (pathname === "/api/v1/staff/schedule/slot") return json(route, SCHEDULE_SLOT);
    if (pathname === "/api/v1/staff/schedule/progress") return json(route, SCHEDULE_PROGRESS);
    if (pathname === "/api/v1/staff/schedule/settings") return json(route, SCHEDULE_SETTINGS);
    if (pathname === "/api/v1/staff/schedule/options") return json(route, SCHEDULE_OPTIONS);
    if (pathname === "/api/v1/staff/schedule/templates") return json(route, SCHEDULE_TEMPLATES);
    if (pathname === "/api/v1/staff/inventory/vehicles")
      return json(route, { items: VEHICLES, can_edit: false, can_set_state: false, can_maintain: false });
    const common = commonAnswer(method, pathname, route);
    if (common) return common;
    return json(route, method === "GET" ? { items: [], next_cursor: null } : { detail: "not_found" }, method === "GET" ? 200 : 404);
  });
}

test.describe("OS4: shift swaps, open shifts and attendance", () => {
  test.use({ viewport: { width: 1280, height: 2300 } });
  test.beforeEach(async ({ page }) => {
    await mockApi(page);
  });

  test("the head of the room: requests to decide, the crew of each duty, rules and counts", async ({ page }) => {
    await signIn(page, ["ops_manager"], "رئيس القاعة الجهوية", { scope_level: "regional", gouvernorat_code: G });
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
    await page.goto("/schedule/exchange");
    await expect(page.getByText("موعد طبي")).toBeVisible();
    await expect(page.getByText("مناوبة الإسعاف النهارية")).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/os4-1-exchange.png` });
    await page.getByRole("button", { name: "رمز اليوم" }).first().click();
    await expect(page.getByText("4821")).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/os4-2-station-code.png` });
  });

  test("who was on the vehicle, from the fleet's log", async ({ page }) => {
    await signIn(page, ["ops_manager"], "رئيس القاعة الجهوية", { scope_level: "regional", gouvernorat_code: G });
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
    await page.goto("/fleet/log");
    const panel = page.getByTestId("crew-log");
    await panel.locator("select").selectOption("v-12");
    await panel.locator('input[type="date"]').fill("2026-11-12");
    await panel.getByRole("button").last().click();
    await expect(page.getByText(/حادث مرور، الطريق 27/)).toBeVisible({ timeout: 15_000 });
    await page.screenshot({ path: `${SHOTS}/os4-3-crew-log.png` });
  });
});
