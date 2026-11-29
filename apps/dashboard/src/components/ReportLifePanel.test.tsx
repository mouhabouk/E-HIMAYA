// covers: OS25, the life of a report («حياة البلاغ»): the stage reached, the waiting stage and its limit, the units'
// and the bodies' lines, the durations, the export, and the closed report read only.
import { screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { IncidentLife } from "../lib/life";
import { fakeApi, renderApp } from "../test/render";
import { ReportLifePanel } from "./ReportLifePanel";

const minutesAgo = (m: number) => new Date(Date.now() - m * 60_000).toISOString();

function life(extra: Partial<IncidentLife> = {}): IncidentLife {
  return {
    incident_id: "inc-1",
    status: "open",
    stage: "on_scene",
    closed: false,
    steps: [
      { key: "received", state: "done", at: minutesAgo(30) },
      { key: "dispatched", state: "done", at: minutesAgo(28) },
      { key: "en_route", state: "done", at: minutesAgo(27) },
      { key: "on_scene", state: "done", at: minutesAgo(19) },
      { key: "controlled", state: "current", since: minutesAgo(19) },
      { key: "closed", state: "todo" },
    ],
    units: [
      {
        assignment_id: "a-1",
        kind: "resource",
        label: "VSAV 1",
        resource_kind: "ambulance",
        unit_name: "وحدة صفاقس الشمالية",
        status: "on_scene",
        steps: [
          { key: "ordered", state: "done", at: minutesAgo(28) },
          { key: "en_route", state: "done", at: minutesAgo(27), source: "app" },
          { key: "on_scene", state: "done", at: minutesAgo(19) },
          { key: "left_scene", state: "current", since: minutesAgo(19) },
          { key: "at_hospital", state: "todo" },
        ],
      },
    ],
    partners: [
      {
        party_id: "p-1",
        body_name: "إقليم الحرس الوطني بصفاقس",
        official_role: "ضابط الاستمرار",
        steps: [
          { key: "informed", state: "done", at: minutesAgo(27) },
          { key: "called", state: "failed", note: "no_answer" },
          { key: "committed", state: "todo" },
        ],
      },
    ],
    ...extra,
  };
}

describe("ReportLifePanel", () => {
  it("shows the stage reached, the units, the bodies and the durations", async () => {
    const api = fakeApi({ incidentLife: vi.fn(() => Promise.resolve(life())) });
    renderApp(<ReportLifePanel incidentId="inc-1" />, { api, lang: "ar" });
    const panel = await screen.findByRole("region", { name: /حياة البلاغ/ });
    expect(within(panel).getAllByText("على المكان").length).toBeGreaterThan(0);
    expect(within(panel).getByText("تحت السيطرة").closest("li")).toHaveAttribute("aria-current", "step");
    expect(within(panel).getByText("VSAV 1")).toBeInTheDocument();
    expect(within(panel).getByText("تطبيق التدخل الميداني")).toBeInTheDocument();
    expect(within(panel).getByText("إقليم الحرس الوطني بصفاقس")).toBeInTheDocument();
    expect(within(panel).getByText("لا رد")).toBeInTheDocument();
    // Received → on scene: eleven minutes.
    expect(within(panel).getByText("11 د")).toBeInTheDocument();
    expect(within(panel).getByRole("group", { name: "سجل المراحل" })).toBeInTheDocument();
  });

  it("turns a stage waiting past its limit orange", async () => {
    const waiting = life({
      stage: "received",
      steps: [
        { key: "received", state: "done", at: minutesAgo(6) },
        { key: "dispatched", state: "current", since: minutesAgo(6), late_after_min: 3 },
        { key: "en_route", state: "todo" },
      ],
      units: [],
      partners: null,
    });
    const api = fakeApi({ incidentLife: vi.fn(() => Promise.resolve(waiting)) });
    const { container } = renderApp(<ReportLifePanel incidentId="inc-1" />, { api, lang: "ar" });
    expect(await screen.findByText("تجاوز المهلة · 6 د")).toBeInTheDocument();
    expect(container.querySelector(".stage-track__step--late")).not.toBeNull();
    expect(screen.getByText("لم يُعطَ أي أمر تكليف بعد.")).toBeInTheDocument();
  });

  it("keeps a closed report read only", async () => {
    const closed = life({
      closed: true,
      stage: "closed",
      steps: [
        { key: "received", state: "done", at: minutesAgo(90) },
        { key: "closed", state: "done", at: minutesAgo(10) },
      ],
    });
    const api = fakeApi({ incidentLife: vi.fn(() => Promise.resolve(closed)) });
    renderApp(<ReportLifePanel incidentId="inc-1" />, { api, lang: "ar" });
    expect(await screen.findByText("للقراءة فقط")).toBeInTheDocument();
    expect(screen.getByText("البلاغ مغلق: حياته محفوظة للقراءة فقط.")).toBeInTheDocument();
  });
});
