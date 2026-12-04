import { vi } from "vitest";
import type { AxisLesson, AxisShare, crisisApi } from "../lib/crisis";
import { BUILDING_FILE, BUILDING_GRID, BUILDINGS_STATE, DIRECTIVES, EXPOSURE, EXPOSURE_STATE, first, JENDOUBA_AXIS, NABEUL_AXIS, NABEUL_DETAIL, overview, REQUEST, SITREPS, SOUSSE_AXIS, SUGGESTIONS } from "./crisisData";

export * from "./crisisData";

type CrisisApi = ReturnType<typeof crisisApi>;

export const LESSON: AxisLesson = {
  id: "l1",
  axis_id: "a1",
  kind: "recommendation",
  text: "خط اتصال مباشر مع الحرس الوطني",
  owner: "قاعة العمليات",
  due_on: "2026-12-20",
  status: "open",
  proof: null,
  drop_reason: null,
  overdue: false,
  deposited_at: null,
  created_by_name: "رئيس القاعة",
  created_at: "2026-12-02T10:00:00Z",
  updated_by_name: null,
  updated_at: "2026-12-02T10:00:00Z",
};

export const SHARE: AxisShare = {
  id: "s1",
  axis_id: "a1",
  body_id: "b1",
  body_name: "الحرس البحري",
  request: "طلب الحرس البحري بالهاتف",
  status: "shared",
  shared_by_name: "رئيس القاعة",
  shared_at: "2026-12-04T10:00:00Z",
  withdrawn_by_name: null,
  withdrawn_at: null,
  withdraw_reason: null,
};

export function fakeCrisisApi(): CrisisApi {
  return {
    crisisAxes: vi.fn((status: "open" | "closed") => Promise.resolve(status === "open" ? [NABEUL_AXIS, JENDOUBA_AXIS, SOUSSE_AXIS] : [])),
    crisisAxis: vi.fn(() => Promise.resolve(NABEUL_DETAIL)),
    disasterMap: vi.fn(() =>
      Promise.resolve({
        figures: NABEUL_AXIS.figures,
        areas: [{ id: NABEUL_AXIS.id, level: NABEUL_AXIS.level, area: NABEUL_AXIS.area }],
        incidents: NABEUL_DETAIL.incidents,
        shelters: NABEUL_DETAIL.shelters,
        evacuations: NABEUL_DETAIL.evacuations,
      }),
    ),
    openAxis: vi.fn(() => Promise.resolve(NABEUL_AXIS)),
    updateAxis: vi.fn(() => Promise.resolve(NABEUL_AXIS)),
    escalateAxis: vi.fn(() => Promise.resolve(NABEUL_AXIS)),
    closeAxis: vi.fn(() => Promise.resolve(NABEUL_AXIS)),
    axisSuggestions: vi.fn(() => Promise.resolve(SUGGESTIONS)),
    attachAxisIncident: vi.fn(() => Promise.resolve(undefined)),
    detachAxisIncident: vi.fn(() => Promise.resolve(undefined)),
    dismissAxisSuggestion: vi.fn(() => Promise.resolve(undefined)),
    addShelter: vi.fn(() => Promise.resolve(first(NABEUL_DETAIL.shelters))),
    updateShelter: vi.fn(() => Promise.resolve(first(NABEUL_DETAIL.shelters))),
    addEvacuation: vi.fn(() => Promise.resolve(first(NABEUL_DETAIL.evacuations))),
    updateEvacuation: vi.fn(() => Promise.resolve(first(NABEUL_DETAIL.evacuations))),
    raiseNeed: vi.fn(() => Promise.resolve(first(NABEUL_DETAIL.needs))),
    needMet: vi.fn(() => Promise.resolve(first(NABEUL_DETAIL.needs))),
    issueAxisDirective: vi.fn(() => Promise.resolve(first(DIRECTIVES))),
    axisDirectiveStatus: vi.fn(() => Promise.resolve(first(DIRECTIVES))),
    directiveBodyStatus: vi.fn(() => Promise.resolve(first(DIRECTIVES))),
    bodyDirectives: vi.fn(() => Promise.resolve({ items: [] })),
    draftSitrep: vi.fn(() => Promise.resolve(first(SITREPS))),
    sendSitrep: vi.fn(() => Promise.resolve(first(SITREPS))),
    declarationRequests: vi.fn(() => Promise.resolve([REQUEST])),
    requestDeclaration: vi.fn(() => Promise.resolve(REQUEST)),
    decideRequest: vi.fn(() => Promise.resolve({ ...REQUEST, status: "accepted" as const, axis_id: "ax-nabeul" })),
    crisisCommand: vi.fn(() => Promise.resolve(overview("minister"))),
    crisisBoundaries: vi.fn(() => Promise.resolve({ type: "FeatureCollection" as const, features: [] })),
    crisisExposure: vi.fn(() => Promise.resolve(EXPOSURE_STATE)),
    computeExposure: vi.fn(() => Promise.resolve(EXPOSURE)),
    crisisExposureMap: vi.fn(() => Promise.resolve([EXPOSURE])),
    axisBuildings: vi.fn(() => Promise.resolve(BUILDINGS_STATE)),
    axisBuilding: vi.fn(() => Promise.resolve(BUILDING_FILE)),
    buildingGrid: vi.fn(() => Promise.resolve(BUILDING_GRID)),
    buildingWarning: vi.fn(() => Promise.resolve({ building: 1, warning_id: "w1" })),
    buildingSectors: vi.fn(() => Promise.resolve(BUILDINGS_STATE)),
    buildingsMap: vi.fn(() =>
      Promise.resolve([
        {
          axis: BUILDINGS_STATE.axis,
          counts: BUILDINGS_STATE.counts,
          people_out: 12,
          shelter_gap: 4,
          points: BUILDINGS_STATE.buildings.map((b) => ({ id: b.id, number: b.number, lat: b.lat, lon: b.lon, colour: b.colour, use: b.use, address: b.address })),
        },
      ]),
    ),
    axisLessons: vi.fn(() => Promise.resolve([LESSON])),
    exportAxisLessons: vi.fn(() => Promise.resolve({ blob: new Blob(["x"]), filename: "crisis-lessons.csv" })),
    addAxisLesson: vi.fn(() => Promise.resolve(LESSON)),
    editAxisLesson: vi.fn(() => Promise.resolve({ ...LESSON, status: "done" as const, proof: "مذكرة 12" })),
    dropAxisLesson: vi.fn(() => Promise.resolve({ ...LESSON, status: "dropped" as const, drop_reason: "مكررة" })),
    depositAxisLessons: vi.fn(() => Promise.resolve({ memory_id: "m1", deposited: 1 })),
    axisShares: vi.fn(() => Promise.resolve([SHARE])),
    exportAxisShares: vi.fn(() => Promise.resolve({ blob: new Blob(["x"]), filename: "crisis-axis-shares.csv" })),
    shareAxis: vi.fn(() => Promise.resolve({ ...SHARE, id: "s2", body_id: null, body_name: null })),
    withdrawAxisShare: vi.fn(() => Promise.resolve({ ...SHARE, status: "withdrawn" as const, withdraw_reason: "انتهى الغرض" })),
  };
}
