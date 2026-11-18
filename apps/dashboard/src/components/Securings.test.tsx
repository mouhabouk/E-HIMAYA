// covers: OS21 (docs/phase-os21/design-os21.md): the tab «التأمينات» of the programmes, its running half with the
// large-event name, the closed half with its archive map, and a securing opened with its sections.
import { fireEvent, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { SecuringDetail, SecuringSummary, SecuringsList, Suggestion } from "../lib/securings";
import { OPS_MANAGER_CLAIMS } from "../test/phase9Fixtures";
import { fakeApi, fakeAuth, renderApp } from "../test/render";
import { ProgrammesPage } from "../pages/ProgrammesPage";

vi.mock("./LazyMap", () => ({
  LazyMapView: (props: { ariaLabel: string; pois?: { title: string }[] }) => (
    <div data-testid="map" aria-label={props.ariaLabel}>
      {props.pois?.map((p) => (
        <span key={p.title}>{p.title}</span>
      ))}
    </div>
  ),
}));

const SUMMARY: SecuringSummary = {
  id: "s1",
  ref: "SEC-61-2026-0001",
  type_key: "presence",
  family: "presence",
  base: "presence",
  label: "حضور وقائي (تظاهرة كبرى)",
  color: "teal",
  icon: "stadium",
  level: "major",
  title: "مقابلة الدربي [SIM]",
  gouvernorat_code: 61,
  extra_gouvernorats: [],
  place_name: "ملعب الطيب المهيري",
  lat: 34.74,
  lon: 10.76,
  org: null,
  source: "room",
  starts_at: "2026-11-20T14:00:00Z",
  ends_at: "2026-11-20T18:00:00Z",
  attendance: 12000,
  commander_name: "سامي",
  status: "running",
  resources: 2,
  cases: 3,
  report_state: null,
  closed_at: null,
  closure_digest: null,
  closed_by_name: null,
  closed_by_number: null,
};

const LIST: SecuringsList = {
  items: [SUMMARY],
  types: [
    {
      id: "t1",
      key: "presence",
      base: "presence",
      family: "presence",
      builtin: true,
      names: ["حضور وقائي", "Présence préventive", "Preventive presence"],
      color: "teal",
      icon: "stadium",
      fields: [],
      secret: false,
      active: true,
      gouvernorat_code: null,
    },
  ],
  can_create: true,
  can_types: true,
  scope: { national: false, gouvernorats: [61], granted: [] },
};

const DETAIL: SecuringDetail = {
  ...SUMMARY,
  description: "4 مداخل",
  fields: {},
  level_reasons: ["attendance"],
  level_note: "12000 متفرج",
  level_by_name: "منير",
  level_at: "2026-11-20T10:00:00Z",
  case_threshold: 5,
  commander_subject: "x",
  resource_list: [],
  documents: [],
  case_list: [],
  log: [],
  report: null,
  lessons: [],
  cancel_reason: null,
  pending_reason: null,
  pending_count: 0,
  can: { edit: true, upgrade: true, close: true, review: true, lessons: true },
};

const ROOM = { ...OPS_MANAGER_CLAIMS, gouvernorat_code: "61" };

describe("securings tab", () => {
  it("lists the running securings with the large-event name and opens one", async () => {
    const api = fakeApi({
      securings: vi.fn(() => Promise.resolve(LIST)),
      securing: vi.fn(() => Promise.resolve(DETAIL)),
      securingSuggestion: vi.fn(() => new Promise<Suggestion>(() => undefined)),
      gouvernorats: vi.fn(() => Promise.resolve([])),
    });
    renderApp(<ProgrammesPage view="securings" />, { api, auth: fakeAuth(ROOM), path: "/programmes/securings" });
    expect(await screen.findByText("مقابلة الدربي [SIM]")).toBeInTheDocument();
    expect(screen.getAllByText("حضور وقائي (تظاهرة كبرى)").length).toBeGreaterThan(0);
    fireEvent.click(screen.getByText("مقابلة الدربي [SIM]"));
    expect(await screen.findByText("4 مداخل")).toBeInTheDocument();
    expect(api.securing).toHaveBeenCalledWith("s1", expect.anything());
  });

  it("shows the closed half with its archive map", async () => {
    const closed = {
      ...SUMMARY,
      id: "s2",
      status: "closed" as const,
      title: "معرض صفاقس [SIM]",
      closure_digest: "a".repeat(64),
      closed_at: "2026-11-21T09:00:00Z",
      closed_by_name: "منير الصفاقسي",
      closed_by_number: "61-4417",
    };
    const api = fakeApi({
      securings: vi.fn(() => Promise.resolve(LIST)),
      closedSecurings: vi.fn(() => Promise.resolve([closed])),
      gouvernorats: vi.fn(() => Promise.resolve([])),
    });
    renderApp(<ProgrammesPage view="closed" />, { api, auth: fakeAuth(ROOM), path: "/programmes/securings/closed" });
    const map = await screen.findByTestId("map");
    expect(map).toHaveTextContent("معرض صفاقس [SIM]");
    // Who closed it, by name and number (Yamen 2026-11-19).
    expect(screen.getByRole("columnheader", { name: "أغلقه" })).toBeInTheDocument();
    expect(screen.getByText("منير الصفاقسي")).toBeInTheDocument();
    expect(screen.getByText("61-4417")).toBeInTheDocument();
  });

  it("lists the recommendations not done at the closure and takes the room agent's reason", async () => {
    const lesson = {
      id: "l1",
      securing_id: "s1",
      kind: "recommendation" as const,
      text: "نقطة إسعاف عند المدخل 1",
      owner: "الإدارة الجهوية",
      due_on: null,
      status: "open" as const,
      proof: null,
      overdue: false,
      created_by_name: null,
      updated_at: "2026-11-20T19:00:00Z",
    };
    const api = fakeApi({
      securings: vi.fn(() => Promise.resolve(LIST)),
      securing: vi.fn(() => Promise.resolve({ ...DETAIL, lessons: [lesson] })),
      securingSuggestion: vi.fn(() => new Promise<Suggestion>(() => undefined)),
      closeSecuring: vi.fn(() => Promise.resolve({ ...DETAIL, status: "closed" as const })),
      gouvernorats: vi.fn(() => Promise.resolve([])),
    });
    renderApp(<ProgrammesPage view="securings" />, { api, auth: fakeAuth(ROOM), path: "/programmes/securings" });
    fireEvent.click(await screen.findByText("مقابلة الدربي [SIM]"));
    fireEvent.click(await screen.findByRole("button", { name: "غلق بتقرير" }));
    expect(screen.getByText("توصيات غير منجزة (1)")).toBeInTheDocument();
    expect(screen.getAllByText("نقطة إسعاف عند المدخل 1").length).toBeGreaterThan(1);
    fireEvent.change(screen.getByLabelText("حوصلة القاعة"), { target: { value: "مرّت المقابلة دون حوادث" } });
    const confirm = screen.getByRole("button", { name: "غلق التأمين" });
    expect(confirm).toBeDisabled();
    fireEvent.change(screen.getByLabelText("تعليل الغلق مع توصيات غير منجزة"), {
      target: { value: "تتابعها الإدارة الجهوية قبل المقابلة القادمة" },
    });
    fireEvent.click(confirm);
    await vi.waitFor(() =>
      expect(api.closeSecuring).toHaveBeenCalledWith("s1", "مرّت المقابلة دون حوادث", "تتابعها الإدارة الجهوية قبل المقابلة القادمة"),
    );
  });
});
