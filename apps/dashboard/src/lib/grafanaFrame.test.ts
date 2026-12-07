import { describe, expect, it } from "vitest";

import { grafanaFrameUrl } from "./systemApi";

const board = {
  uid: "ehimaya-pulse",
  name_ar: "نبض المنظومة",
  name_fr: "Pouls",
  name_en: "Pulse",
  path: "/d/ehimaya-pulse/pulse",
};

describe("grafanaFrameUrl", () => {
  it("opens the board in kiosk mode with the theme and no board controls", () => {
    const url = grafanaFrameUrl("https://grafana.example.tn/", board, false, "fr");
    expect(url.startsWith("https://grafana.example.tn/d/ehimaya-pulse/pulse?")).toBe(true);
    expect(url).toContain("theme=light");
    expect(url).toContain("lang=fr-FR");
    expect(url).toMatch(/[?&]kiosk(&|$)/);
    expect(url).toMatch(/[?&]_dash\.hideVariables(&|$)/);
    expect(url).not.toContain("hideTimePicker");
  });

  it("hides the time picker on the wall screen", () => {
    const url = grafanaFrameUrl("https://grafana.example.tn", board, true, "ar", true);
    expect(url).toContain("theme=dark");
    expect(url).toMatch(/[?&]_dash\.hideTimePicker(&|$)/);
    expect(url).not.toMatch(/=(&|$)/);
  });
});
