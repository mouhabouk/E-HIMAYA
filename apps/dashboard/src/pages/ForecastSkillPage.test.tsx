import { screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { fakeApi, fakeAuth, renderApp } from "../test/render";
import { ForecastSkillPage } from "./ForecastSkillPage";

const HEAD = { sub: "h-1", name: "Hela Head", realm_access: { roles: ["ops_manager"] }, gouvernorat_code: "61" };

describe("ForecastSkillPage (report 20, ط3 and ط4)", () => {
  it("shows the forecast against the observed, what followed each suggestion and the warned incidents", async () => {
    const weatherSkill = vi.fn(() =>
      Promise.resolve({
        month: "2026-12",
        scores: [
          {
            gouvernorat_code: 61,
            metric: "wind_gust",
            threshold: 70,
            days: 4,
            hits: 1,
            misses: 1,
            false_alarms: 1,
            pod: 0.5,
            far: 0.5,
            lead_days: 2,
            simulated: true,
          },
        ],
        suggestions: [
          {
            id: "s-1",
            metric: "fire_danger",
            severity: "high",
            status: "accepted",
            gouvernorat_codes: [61],
            created_at: "2026-12-03T09:00:00Z",
            valid_until: "2026-12-03T21:00:00Z",
            incidents: 1,
            first_after_h: 5,
            measured: true,
            simulated: true,
          },
        ],
        incidents: [
          { incident_id: "i-1", category: "fire", gouvernorat_code: 61, opened_at: "2026-12-03T14:00:00Z", warned: true, lead_h: 5 },
          { incident_id: "i-2", category: "flood", gouvernorat_code: 61, opened_at: "2026-12-09T14:00:00Z", warned: false, lead_h: null },
        ],
      }),
    );
    renderApp(<ForecastSkillPage />, {
      api: fakeApi({ weatherSkill }),
      auth: fakeAuth(HEAD),
      lang: "ar",
      path: "/weather/suggestions/skill",
    });
    const scores = await screen.findByRole("region", { name: "التوقع مقابل المرصود" });
    const row = within(scores).getByRole("row", { name: /هبات الرياح/ });
    expect(row).toHaveTextContent("50");
    expect(screen.getByText("1 تدخل، أولها بعد 5 ساعة")).toBeInTheDocument();
    expect(screen.getByText("سبق إنذارٌ 1 من 2 تدخلا جويا.")).toBeInTheDocument();
    expect(screen.getByText("دون إنذار")).toBeInTheDocument();
    expect(screen.getByRole("group", { name: "تصدير تقرير النجاعة" })).toBeInTheDocument();
    expect(weatherSkill).toHaveBeenCalledWith(expect.stringMatching(/^\d{4}-\d{2}$/), expect.anything());
  });
});
