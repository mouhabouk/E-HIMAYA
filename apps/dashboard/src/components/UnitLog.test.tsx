// covers: OS12 (docs/phase-os12/design-os12.md): the unit activity log in the mission and in the crisis axis.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { correctionsOf, unitLogCounts, type UnitLogSheet, type UnitLogSummary } from "../lib/unitLog";
import { AxisPage } from "../pages/AxisPage";
import { fakeCrisisApi } from "../test/crisisFixtures";
import { makeIncidentDetail } from "../test/fixtures";
import { makeAssignment } from "../test/opsFixtures";
import { fakeApi, fakeAuth, OPERATOR_CLAIMS, renderApp } from "../test/render";
import { OperationsPanel } from "./OperationsPanel";

const SUMMARY: UnitLogSummary = {
  incident_id: "i-1",
  incident_title: "[SIM] حريق غابة جبل بني مطير",
  unit_id: "u-1",
  unit: "وحدة عين دراهم",
  leader: "النقيب سامي الماجري",
  vehicles: ["FPT-12"],
  people: 2,
  lines: 4,
  state: "review",
  since: "2026-11-16T09:00:00Z",
  until: "2026-11-16T15:00:00Z",
  confirmed_at: null,
  reminded_at: null,
  assignment_id: "a-1",
  assignment_ids: ["a-1"],
};

const SHEET: UnitLogSheet = {
  incident_id: "i-1",
  incident_title: SUMMARY.incident_title,
  incident_number: "INC-2026-0042",
  place: "عين دراهم",
  axis_id: "ax-nabeul",
  axis_name: "حرائق جندوبة",
  unit_id: "u-1",
  unit: SUMMARY.unit,
  leader: SUMMARY.leader,
  since: SUMMARY.since,
  until: SUMMARY.until,
  people: [
    { name: "سامي الماجري", rank: "نقيب", function: "قائد", vehicle: "FPT-12", since: null, until: null },
    { name: "أنيس الطرابلسي", rank: "عريف", function: "سائق", vehicle: "FPT-12", since: null, until: null },
  ],
  vehicles: [
    {
      assignment_id: "a-1",
      label: "FPT-12",
      kind: "fire_engine",
      kind_label: "شاحنة إطفاء",
      status: "released",
      since: SUMMARY.since,
      until: SUMMARY.until,
      distance_km: 38,
      used: ["ماء 6000 ل"],
    },
  ],
  lines: [
    { key: "v-1", at: "2026-11-16T09:00:00Z", source: "vehicle", text: "أمر المهمة", kind: null, corrects: null, about: [], author: null, after_confirm: false },
    { key: "s-1", at: "2026-11-16T10:30:00Z", source: "sitrep", text: "تقرير الوضع: الحريق يتمدّد", kind: null, corrects: null, about: [], author: null, after_confirm: false },
    { key: "l-1", at: "2026-11-16T11:00:00Z", source: "leader", text: "تزوّد بالماء", kind: "water_fuel", corrects: null, about: ["FPT-12"], author: "سامي الماجري", after_confirm: false },
    { key: "l-2", at: "2026-11-16T11:05:00Z", source: "leader", text: "الساعة الصحيحة 10:40", kind: "correction", corrects: "s-1", about: [], author: "سامي الماجري", after_confirm: false },
  ],
  state: "review",
  confirmation: null,
  reminded_at: null,
  addenda: [],
  can_add: false,
  can_confirm: false,
};

describe("unit log helpers", () => {
  it("keeps a correction under its line and counts the axis", () => {
    expect(correctionsOf(SHEET.lines).get("s-1")?.map((l) => l.key)).toEqual(["l-2"]);
    expect(unitLogCounts([SUMMARY, { ...SUMMARY, unit_id: "u-2", state: "confirmed", people: 3 }])).toEqual({
      units: 2,
      people: 5,
      draft: 0,
      review: 1,
      confirmed: 1,
    });
  });
});

describe("the unit log in the mission (OS12)", () => {
  it("opens the unit's sheet from the vehicle and reminds the leader", async () => {
    const api = fakeApi({
      unitLogs: vi.fn(() => Promise.resolve([SUMMARY])),
      unitLog: vi.fn(() => Promise.resolve(SHEET)),
      unitLogRemind: vi.fn(() => Promise.resolve({ ...SUMMARY, reminded_at: "2026-11-16T17:00:00Z" })),
    });
    renderApp(
      <OperationsPanel incident={makeIncidentDetail({ assignments: [makeAssignment({ status: "released" })], callouts: [] })} />,
      { api, auth: fakeAuth({ ...OPERATOR_CLAIMS, realm_access: { roles: ["ops_manager"] } }), lang: "ar" },
    );
    fireEvent.click(await screen.findByRole("button", { name: /سجل نشاط الوحدة/ }));
    const sheet = await screen.findByRole("article", { name: "سجل نشاط الوحدة: وحدة عين دراهم" });
    expect(within(sheet).getByText("أنيس الطرابلسي")).toBeInTheDocument();
    expect(within(sheet).getByText("تقرير الوضع", { selector: ".pill" })).toBeInTheDocument();
    expect(within(sheet).getByText(/الساعة الصحيحة 10:40/).closest("li")).toHaveClass("ulog__line--correction");
    expect(within(sheet).getByText(/بانتظار مراجعة القائد/)).toBeInTheDocument();
    fireEvent.click(within(sheet).getByRole("button", { name: "تذكير القائد" }));
    await waitFor(() => expect(api.unitLogRemind).toHaveBeenCalledWith("i-1", "u-1"));
    expect(api.unitLog).toHaveBeenCalledWith("i-1", "u-1", expect.anything());
  });

  it("shows no button when the administrator hides the sheet", async () => {
    const api = fakeApi({
      unitLogs: vi.fn(() => Promise.resolve([SUMMARY])),
      myFeatures: vi.fn(() => Promise.resolve({ granted: [], hidden: ["incidents.unit_log"], lent: {} })),
    });
    renderApp(
      <OperationsPanel incident={makeIncidentDetail({ assignments: [makeAssignment({ status: "released" })], callouts: [] })} />,
      { api, auth: fakeAuth({ ...OPERATOR_CLAIMS, realm_access: { roles: ["ops_manager"] } }), lang: "ar" },
    );
    await screen.findAllByRole("table");
    await waitFor(() => expect(api.myFeatures).toHaveBeenCalled());
    await waitFor(() => expect(screen.queryByRole("button", { name: /سجل نشاط الوحدة/ })).not.toBeInTheDocument());
  });
});

describe("the unit logs in the crisis axis (OS12)", () => {
  it("counts the sheets, opens one and prints the single file", async () => {
    const createObjectURL = vi.fn(() => "blob:logs");
    Object.assign(URL, { createObjectURL, revokeObjectURL: vi.fn() });
    const api = fakeApi({
      ...fakeCrisisApi(),
      axisUnitLogs: vi.fn(() => Promise.resolve([SUMMARY, { ...SUMMARY, unit_id: "u-2", unit: "وحدة طبرقة", state: "confirmed" as const }])),
      unitLog: vi.fn(() => Promise.resolve(SHEET)),
      axisUnitLogsPrint: vi.fn(() => Promise.resolve({ blob: new Blob(["%PDF"]), filename: "unit-logs.pdf" })),
    });
    renderApp(<AxisPage />, {
      api,
      auth: fakeAuth({ sub: "u-m", name: "Test", realm_access: { roles: ["ops_manager"] }, gouvernorat_code: "21" }),
      lang: "en",
      path: "/axes/ax-nabeul?tab=unit_logs",
      route: "/axes/:id",
    });
    expect(await screen.findByRole("tab", { name: "Unit activity logs" })).toBeInTheDocument();
    expect(await screen.findByText("Waiting for the leader", { selector: ".kpi-tile__label" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Open the sheet of وحدة عين دراهم" }));
    expect(await screen.findByRole("article", { name: "Unit activity log: وحدة عين دراهم" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Print the single file" }));
    await waitFor(() => expect(api.axisUnitLogsPrint).toHaveBeenCalledWith("ax-nabeul"));
    await waitFor(() => expect(createObjectURL).toHaveBeenCalled());
  });
});
