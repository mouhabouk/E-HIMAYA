/**
 * OS1 in the browser (docs/phase-os1/design-os1.md): the alerts also as CAP 1.2 XML. The system administrator shows
 * the export and names the partners; the room proposes the CAP values in the composer and reads the copy of a sent
 * alert; the register marks the alerts that have one. Screenshots for the phase report land in test-results/phase-os1/.
 */
import { readFileSync } from "node:fs";
import { expect, test, type Page } from "@playwright/test";
import { API, baseMock, commonAnswer, json, signIn } from "./phase7Helpers";

const SHOTS = "test-results/phase-os1";
const XML = readFileSync(new URL("./fixtures/cap-os1-sample.xml", import.meta.url), "utf-8");
const N = "/api/v1/staff/notifications";

// ┏━━ SIMULATION ━━ the national CAP setting, the partners and the CAP copies are answered in the browser
// ┃ PRODUCTION: the API builds them (services/api/app/modules/notify/cap.py), tested in tests/test_cap_export.py.
// ┗━━━━━━━━━━━━━━━━
const CAP = {
  enabled: true,
  public: false,
  approval_ref: null,
  approval_date: null,
  status: "Test",
  sender: "cap@protectioncivile.tn",
  sender_name: { ar: "الديوان الوطني للحماية المدنية", fr: "Office national de la protection civile", en: "National Civil Protection Office" },
  contact: "198",
  web: null,
  weather_authority: { ar: "المعهد الوطني للرصد الجوي", fr: "Institut national de la météorologie", en: "National Institute of Meteorology" },
  coastal: true,
  beach_radius_km: 1.5,
};
const SETTINGS = { items: [{ key: "alerts.cap", value: CAP, editable: true, version: 3, updated_by_name: "Admin", updated_at: "2026-11-15T09:00:00Z" }] };
const SENT = "2026-11-15T14:30:00+01:00";
const UNTIL = "2026-11-16T08:30:00+01:00";
const REF = { identifier: "TN-ONPC-A-0f3a91c2-6c1d-4b8e-9a7f-2d5e1b0c4a11-alert", msg_type: "Alert", status: "Test", sent: SENT, expires: UNTIL };
const MESSAGE = {
  id: "m-cap",
  kind: "alert",
  status: "published",
  title: { ar: "تنبيه: أمطار غزيرة على نابل", fr: "Alerte : pluies abondantes sur Nabeul", en: "Alert: heavy rain on Nabeul" },
  body: {
    ar: "أمطار تتجاوز 60 مم في 24 ساعة مع خطر سيلان الأودية.",
    fr: "Plus de 60 mm en 24 h, risque de crue des oueds.",
    en: "Over 60 mm in 24 h, risk of wadi floods.",
  },
  instruction: { ar: "تجنّبوا عبور الأودية. للنجدة: 198.", fr: "Évitez de traverser les oueds. Secours : 198.", en: "" },
  cap_urgency: null,
  cap_certainty: null,
  cap_response: null,
  channels: ["push"],
  topic: null,
  audience: "all",
  user_id: null,
  severity: "high",
  category: "weather",
  hazard: "heavy_rain",
  expires_at: UNTIL,
  area: { gouvernorat_codes: [21], polygon: null },
  created_by: "Rim Editor",
  created_at: SENT,
  published_by: "Sami Operator",
  published_at: SENT,
  cancelled_at: null,
  version: 2,
  stats: { push: { status: "done", sent: 1250, failed: 0 } },
  cap: [REF],
};
const INFO = { ...MESSAGE, id: "m-info", kind: "info", title: { ar: "حملة الوقاية من الحرائق", fr: "Campagne prévention incendies", en: "" }, cap: [] };
const SIDE = {
  enabled: true,
  public: false,
  exportable: true,
  proposed: { urgency: "Expected", certainty: "Likely", response: "Prepare" },
  items: [{ ...REF, xml: XML }],
};
const PARTNERS = {
  items: [
    { id: "p1", name: "المعهد الوطني للرصد الجوي", key_last4: "q7Zk", created_by: "Admin", created_at: "2026-11-15T09:05:00Z", revoked_at: null, last_read_at: "2026-11-15T13:58:00Z" },
    { id: "p2", name: "مشغّل الاتصالات (تجربة البث الخلوي)", key_last4: "Lm2c", created_by: "Admin", created_at: "2026-11-15T09:07:00Z", revoked_at: null, last_read_at: null },
  ],
};
const NABEUL = { code: 21, iso_code: "TN-21", name: "نابل", name_ar: "نابل", name_fr: "Nabeul", delegation_count: 16 };

async function mockApi(page: Page) {
  const m = await baseMock(page);
  await page.route(`${API}/**`, async (route) => {
    const request = route.request();
    const { pathname } = new URL(request.url());
    const method = request.method();
    if (method === "GET" && pathname === "/api/v1/staff/settings") return json(route, SETTINGS);
    if (method === "GET" && pathname === "/api/v1/geo/gouvernorats") return json(route, [NABEUL]);
    const common = commonAnswer(method, pathname, route);
    if (common) return common;
    if (pathname === "/api/v1/staff/settings/cap/partners") return json(route, PARTNERS);
    if (pathname === N) return json(route, { items: [MESSAGE, INFO], next_cursor: null });
    if (pathname === `${N}/m-cap`) return json(route, MESSAGE);
    if (pathname === `${N}/m-cap/cap`) return json(route, SIDE);
    // Report 19 (إ4): the versions an update replaced (a list): none, the alert was never updated.
    if (pathname === `${N}/m-cap/revisions`) return json(route, []);
    if (pathname === `${N}/m-cap/audience`) return json(route, { push: 1250, sms: 0, email: 0 });
    // The ratings of the mobile app (settings page, phase P5b): none yet.
    if (pathname === "/api/v1/staff/app-feedback")
      return json(route, { days: 90, count: 0, average: null, by_stars: {}, by_build: [], remarks: [] });
    if (pathname === "/api/v1/staff/alerts/active") return json(route, [MESSAGE]);
    if (method === "GET") return json(route, { items: [], next_cursor: null });
    m.unexpected.push(`${method} ${pathname}`);
    return json(route, { detail: "not_found" }, 404);
  });
  return m;
}

test.describe("OS1: alerts as CAP 1.2", () => {
  test.use({ viewport: { width: 1440, height: 1300 } });

  test.beforeEach(async ({ page }) => {
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
  });

  test("the system administrator shows the export and names the partners", async ({ page }) => {
    const m = await mockApi(page);
    await signIn(page, ["sysadmin"], "Admin");
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
    await page.goto("/settings");
    const card = page.getByRole("heading", { name: "تصدير التنبيهات بصيغة CAP 1.2" }).locator("xpath=ancestor::section[1]");
    // The export is shown or stopped from the permissions page (axis «cap»); the settings keep the partners' keys.
    await expect(card).toBeVisible();
    const partners = page.getByTestId("cap-partners");
    await expect(partners.getByText("المعهد الوطني للرصد الجوي")).toBeVisible();
    await page.waitForTimeout(1000);
    await card.screenshot({ path: `${SHOTS}/os1-settings.png` });
    await partners.screenshot({ path: `${SHOTS}/os1-partners.png` });
    expect(m.unexpected).toEqual([]);
  });

  test("the room reads the CAP copy of a sent alert", async ({ page }) => {
    const m = await mockApi(page);
    await signIn(page, ["ops_manager"], "Sami Operator");
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
    await page.goto("/notifications/m-cap");
    const panel = page.locator("section", { has: page.getByRole("heading", { name: "نسخة CAP 1.2" }) });
    await expect(panel.getByText("الموجز مغلق: بمفتاح الشريك فقط")).toBeVisible();
    await panel.getByRole("button", { name: "عرض XML" }).click();
    await expect(panel.getByLabel("نص رسالة CAP بصيغة XML")).toContainText("<msgType>Alert</msgType>");
    await panel.scrollIntoViewIfNeeded();
    await panel.screenshot({ path: `${SHOTS}/os1-sent-alert.png` });
    expect(m.unexpected).toEqual([]);
  });

  test("the register marks the alerts that have a CAP copy", async ({ page }) => {
    await mockApi(page);
    await signIn(page, ["ops_manager"], "Sami Operator");
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
    await page.goto("/notifications");
    await expect(page.getByText("CAP · تنبيه · تجريبي")).toBeVisible();
    await page.getByLabel("ما له نسخة CAP فقط").check();
    await expect(page.getByText("حملة الوقاية من الحرائق")).toHaveCount(0);
    await page.getByLabel("ما له نسخة CAP فقط").uncheck();
    await page.locator(".page").first().screenshot({ path: `${SHOTS}/os1-register.png` });
  });

  test("the composer proposes the CAP values of a new alert", async ({ page }) => {
    await mockApi(page);
    await signIn(page, ["ops_manager"], "Sami Operator");
    await page.addInitScript(() => window.localStorage.setItem("ehimaya.lang", "ar"));
    await page.goto("/notifications/new?kind=alert");
    const fields = page.locator("fieldset.cap-fields");
    await expect(fields.getByLabel("الاستعجال")).toBeVisible();
    await fields.getByLabel("الاستعجال").selectOption("Immediate");
    await fields.getByLabel("التعليمات بالعربية").fill("ابتعدوا عن مجاري الأودية. للنجدة: 198.");
    await fields.scrollIntoViewIfNeeded();
    await fields.screenshot({ path: `${SHOTS}/os1-composer.png` });
  });
});
