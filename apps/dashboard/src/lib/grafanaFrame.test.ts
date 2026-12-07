import { describe, expect, it } from "vitest";

import { grafanaFrameUrl } from "./systemApi";

const board = {
  uid: "ehimaya-operations",
  name_ar: "العمليات",
  name_fr: "Opérations",
  name_en: "Operations",
  path: "/d/ehimaya-operations/ehimaya-operations",
};

describe("grafanaFrameUrl", () => {
  it("opens the board in kiosk mode with the theme and no board controls", () => {
    const url = grafanaFrameUrl("https://grafana.example.tn/", board, false, "fr");
    expect(url.startsWith("https://grafana.example.tn/d/ehimaya-operations/ehimaya-operations?")).toBe(true);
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

  it("keeps the gouvernorat of a regional committee's board", () => {
    const regional = { ...board, path: "/d/ehimaya-committee-regional/x?var-gov=%D8%B5%D9%81%D8%A7%D9%82%D8%B3" };
    const url = new URL(grafanaFrameUrl("https://grafana.example.tn", regional, true, "ar"));
    expect(url.searchParams.get("var-gov")).toBe("صفاقس");
    // The variable stays hidden: a regional account never picks another gouvernorat from the frame.
    expect(url.toString()).toMatch(/[?&]_dash\.hideVariables(&|$)/);
  });
});
