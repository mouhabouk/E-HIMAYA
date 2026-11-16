/**
 * The trial space of the training centre in the browser (Yamen 2026-11-16, docs/learning.md §7): a batch opened for
 * one intervention, files brought in from the browser, the interventions with their fixed side, and the sample drawn
 * evenly across them. Simulated archive [SIM]. Screenshots for the review land in test-results/learning-archive/.
 */
import { expect, test, type Page } from "@playwright/test";
import { ARCHIVE, OVERVIEW } from "../src/test/learningFixtures";
import { API, baseMock, commonAnswer, json, signIn } from "./phase7Helpers";

const SHOTS = "test-results/learning-archive";

async function mockApi(page: Page) {
  await baseMock(page);
  let archive = structuredClone(ARCHIVE);
  await page.route(`${API}/**`, async (route) => {
    const request = route.request();
    const { pathname } = new URL(request.url());
    const method = request.method();
    if (pathname === "/api/v1/geo/gouvernorats") {
      const g = (code: number, ar: string, fr: string) => ({
        code,
        iso_code: `TN-${code}`,
        name: ar,
        name_ar: ar,
        name_fr: fr,
        delegation_count: 10,
      });
      return json(route, [
        g(13, "بن عروس", "Ben Arous"),
        g(32, "جندوبة", "Jendouba"),
        g(51, "سوسة", "Sousse"),
      ]);
    }
    const common = commonAnswer(method, pathname, route);
    if (common) return common;
    if (pathname === "/api/v1/staff/learning") return json(route, OVERVIEW);
    if (pathname === "/api/v1/staff/learning/archive")
      return json(route, archive);
    if (
      pathname === "/api/v1/staff/learning/archive/batches" &&
      method === "POST"
    ) {
      const body = request.postDataJSON() as Record<string, unknown>;
      archive = {
        ...archive,
        batches: [
          {
            ...(ARCHIVE.batches[2] as (typeof ARCHIVE.batches)[number]),
            ...body,
            id: "b-new",
            items: 0,
            bytes: 0,
            sampled: 0,
            side: "train",
            created_at: "2026-11-16T09:00:00Z",
          },
          ...archive.batches,
        ],
      };
      return json(
        route,
        {
          id: "b-new",
          side: "train",
          frame_every_s: body.frame_every_s ?? null,
        },
        201,
      );
    }
    if (pathname.endsWith("/files") && method === "POST") {
      return json(route, { status: "added", id: "i" });
    }
    if (
      pathname === "/api/v1/staff/learning/archive/sample" &&
      method === "POST"
    ) {
      const victims = {
        ...archive.totals.victims,
        sampled: 85,
        sampled_train: 85,
        sampled_interventions: 1,
      };
      archive = {
        ...archive,
        totals: { ...archive.totals, victims },
        batches: archive.batches.map((b) =>
          b.id === "b-3" ? { ...b, sampled: 50 } : b,
        ),
      };
      return json(route, {
        task: "victims",
        added: 50,
        sampled: 50,
        available: 85,
      });
    }
    return json(
      route,
      method === "GET"
        ? { items: [], next_cursor: null }
        : { detail: "not_found" },
      method === "GET" ? 200 : 404,
    );
  });
}

test.describe("training centre, trial space", () => {
  test.use({
    viewport: { width: 1360, height: 900 },
    deviceScaleFactor: 2,
    locale: "ar-TN",
  });

  test.beforeEach(async ({ page }) => {
    await mockApi(page);
    await signIn(page, ["sysadmin"], "Yamen Admin");
    await page.addInitScript(() =>
      window.localStorage.setItem("ehimaya.lang", "ar"),
    );
  });

  test("a batch, its files and the sample", async ({ page }) => {
    await page.goto("/settings/ai/learning");
    await page
      .getByRole("tab", { name: "فضاء التجربة: أرشيف الديوان" })
      .click();
    await expect(
      page.getByRole("rowheader", { name: /حريق غابة عين دراهم/ }),
    ).toBeVisible();
    // The page scrolls inside the frame: a tall window shows the whole space at once.
    await page.setViewportSize({ width: 1360, height: 2050 });
    await page.screenshot({ path: `${SHOTS}/1-trial-space.png` });
    await page.setViewportSize({ width: 1360, height: 900 });

    const step1 = page.locator("section", {
      has: page.getByRole("heading", { name: "دفعة جديدة: تدخل واحد" }),
    });
    await step1.getByRole("radio", { name: "ضحايا" }).check({ force: true });
    await step1.getByRole("radio", { name: "فيديو" }).check({ force: true });
    await step1.getByRole("radio", { name: "ثانيتين" }).check({ force: true });
    await step1
      .getByLabel("التدخل", { exact: true })
      .fill("غرق شاطئ حمام سوسة، أوت 2025");
    await step1.getByLabel("تاريخ التدخل").fill("2025-08-14");
    await step1.getByLabel("الولاية").selectOption({ label: "سوسة" });
    await step1
      .getByLabel("مرجع الموافقة الكتابية للديوان")
      .fill("مراسلة 114/2026");
    await step1.getByLabel(/دفعة تجريبية/).check();
    await step1.screenshot({ path: `${SHOTS}/2-new-batch.png` });
    await step1.getByRole("button", { name: "افتح الدفعة" }).click();

    const step2 = page.locator("section", {
      has: page.getByRole("heading", { name: "جلب الملفات" }),
    });
    await expect(step2.getByLabel("الدفعة")).toHaveValue("b-new");
    // [SIM] the third file is the same as an earlier one.
    let count = 0;
    await page.route(
      `${API}/api/v1/staff/learning/archive/batches/b-new/files`,
      (route) =>
        json(route, { status: count++ === 2 ? "duplicate" : "added", id: "i" }),
    );
    const files = [1, 2, 3, 4].map((n) => ({
      name: `clip-${n}.mp4`,
      mimeType: "video/mp4",
      buffer: Buffer.from([0, 0, 0, 24]),
    }));
    await step2.getByLabel("اختر الفيديوهات").setInputFiles(files);
    await expect(step2.getByText(/4 من 4/)).toBeVisible();
    await step2
      .locator("details")
      .evaluate((d) => ((d as HTMLDetailsElement).open = true));
    await step2.screenshot({ path: `${SHOTS}/3-bring-files.png` });

    const step3 = page.locator("section", {
      has: page.getByRole("heading", { name: "عينة التدريب" }),
    });
    await step3.getByRole("button", { name: "اسحب العينة" }).nth(1).click();
    await expect(step3.getByText(/أُضيف 50 ملف/)).toBeVisible();
    await step3.screenshot({ path: `${SHOTS}/4-sample.png` });
    const list = page.locator("section", {
      has: page.getByRole("heading", { name: "التدخلات المجلوبة" }),
    });
    await list.screenshot({ path: `${SHOTS}/5-interventions.png` });
  });
});
