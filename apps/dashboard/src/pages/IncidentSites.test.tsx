import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { Route, Routes } from "react-router";
import { ApiError } from "../lib/api";
import {
  checkSitesSettings,
  parsePeriods,
  presetPeriod,
  sitesSettingsOf,
  type SitePlace,
  type SitesBoard,
  type SitesCompare,
} from "../lib/incidentSites";
import { fakeApi, fakeAuth, renderApp } from "../test/render";
import { IncidentCountPage, IncidentSitesPage } from "./IncidentSitesPage";

vi.mock("../components/LazyMap", () => ({
  LazyMapView: (props: { ariaLabel: string; pois?: { id: string; count?: number; colour?: string }[] }) => (
    <div data-testid="map" aria-label={props.ariaLabel} data-pois={props.pois?.length ?? 0}>
      {props.pois?.map((p) => (
        <span key={p.id} data-testid="poi" data-colour={p.colour} data-count={p.count ?? ""} />
      ))}
    </div>
  ),
}));

const MANAGER = {
  sub: "5f0c8e4a-1b2c-4d3e-8f90-a1b2c3d4e5f6",
  name: "Hedi Manager",
  realm_access: { roles: ["ops_manager"] },
  scope_level: "national",
};

const ROAD = {
  key: "road",
  names: { ar: "حادث مرور", fr: "Accident de la route", en: "Road accident" },
  colour: "#7838A0",
  category: "traffic_accident",
  classification: null,
  radius_m: null,
  suggest_aw: true,
  shown: true,
};
const FOREST = { ...ROAD, key: "forest_fire", names: { ar: "حريق غابات", fr: "Feu de forêt", en: "Forest fire" }, colour: "#C25E00", category: "fire", classification: "forest_fire", radius_m: 200, suggest_aw: false };

const BOARD: SitesBoard = {
  from: "2026-10-19",
  to: "2026-11-17",
  rules: { radius_m: 50, accuracy_max_m: 30, repeat: 3, repeat_months: 12 },
  kinds: [FOREST, ROAD],
  totals: { interventions: 5, places: 2, recurring: 1, approximate: 1 },
  by_kind: [
    { kind: "road", interventions: 4, places: 1, recurring: 1 },
    { kind: "forest_fire", interventions: 1, places: 1, recurring: 0 },
  ],
  places: [
    {
      key: "road:i-1",
      kind: "road",
      lat: 34.74,
      lon: 10.76,
      count: 4,
      approximate: false,
      recurring: true,
      first: "2026-10-20T08:00:00Z",
      last: "2026-11-15T08:00:00Z",
      units: ["مركز صفاقس"],
      gouvernorat_code: 61,
      suggest: true,
      aw_marker_id: null,
    },
    {
      key: "forest_fire:i-9",
      kind: "forest_fire",
      lat: 35.1,
      lon: 9.1,
      count: 1,
      approximate: true,
      recurring: false,
      first: "2026-11-01T08:00:00Z",
      last: "2026-11-01T08:00:00Z",
      units: [],
      gouvernorat_code: 61,
      suggest: false,
      aw_marker_id: null,
    },
  ],
};

const [ROAD_PLACE] = BOARD.places as [SitePlace, ...SitePlace[]];

const at = (pattern: string, el: React.ReactNode) => (
  <Routes>
    <Route path={pattern} element={el} />
    <Route path="*" element={null} />
  </Routes>
);

describe("IncidentSitesPage", () => {
  it("draws one point per place in its kind's colour, lists the recurring places and proposes one to the dangerous addresses", async () => {
    const api = fakeApi({
      sitesBoard: vi.fn(() => Promise.resolve(BOARD)),
      units: vi.fn(() => Promise.resolve([])),
      sitesPlace: vi.fn(() =>
        Promise.resolve({
          ...ROAD_PLACE,
          events: [
            { incident_id: "i-1", at: "2026-11-15T08:00:00Z", title: "حادث على الطريق", unit: "مركز صفاقس", vehicle: "إسعاف 12", accuracy_m: 8, approximate: false, lat: 34.74, lon: 10.76 },
          ],
        }),
      ),
      sitesSuggest: vi.fn(() => Promise.resolve({ marker_id: "m-1", status: "pending" })),
    });
    renderApp(at("/analytics/sites", <IncidentSitesPage />), {
      api,
      auth: fakeAuth(MANAGER),
      lang: "ar",
      path: "/analytics/sites?from=2026-10-19&to=2026-11-17&kind=road",
    });
    const pois = await screen.findAllByTestId("poi");
    expect(pois).toHaveLength(2);
    expect(pois[0]).toHaveAttribute("data-colour", "#7838A0");
    expect(pois[0]).toHaveAttribute("data-count", "4");
    expect(api.sitesBoard).toHaveBeenCalledWith(
      expect.objectContaining({ from: "2026-10-19", to: "2026-11-17", kinds: ["road"] }),
      expect.anything(),
    );
    expect(screen.getByRole("checkbox", { name: /حادث مرور/ })).toBeChecked();
    const recurring = screen.getByRole("heading", { name: /الأماكن المتكررة/ }).closest("section");
    expect(recurring).not.toBeNull();
    const rows = within(recurring as HTMLElement).getAllByRole("row");
    expect(rows).toHaveLength(2);
    fireEvent.click(within(recurring as HTMLElement).getByRole("button", { name: "بطاقة المكان" }));
    expect(await screen.findByText("إسعاف 12")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "اقتراح على العناوين الخطرة" }));
    expect(await screen.findByText("اكتب العنوان (حرفان على الأقل).")).toBeInTheDocument();
    expect(api.sitesSuggest).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText(/العنوان/), { target: { value: "مفترق طريق المطار" } });
    fireEvent.click(screen.getByRole("button", { name: "اقتراح على العناوين الخطرة" }));
    await waitFor(() =>
      expect(api.sitesSuggest).toHaveBeenCalledWith("road:i-1", "مفترق طريق المطار", expect.objectContaining({ kinds: ["road"] })),
    );
  });

  it("shows the server's refusal of a proposal", async () => {
    const api = fakeApi({
      sitesBoard: vi.fn(() => Promise.resolve(BOARD)),
      units: vi.fn(() => Promise.resolve([])),
      sitesPlace: vi.fn(() => Promise.resolve({ ...ROAD_PLACE, events: [] })),
      sitesSuggest: vi.fn(() => Promise.reject(new ApiError(409, "place_already_marked"))),
    });
    renderApp(at("/analytics/sites", <IncidentSitesPage />), {
      api,
      auth: fakeAuth(MANAGER),
      lang: "ar",
      path: "/analytics/sites?place=road:i-1",
    });
    fireEvent.change(await screen.findByLabelText(/العنوان/), { target: { value: "مفترق" } });
    fireEvent.click(screen.getByRole("button", { name: "اقتراح على العناوين الخطرة" }));
    expect(await screen.findByText("هذا المكان مقترح أو مسجّل بالفعل ضمن العناوين الخطرة.")).toBeInTheDocument();
  });
});

describe("IncidentCountPage", () => {
  it("compares the periods of the address per kind and per gouvernorat, with the share and the change", async () => {
    const data: SitesCompare = {
      periods: [
        { from: "2024-05-01", to: "2025-05-03", days: 368, total: 40 },
        { from: "2025-05-04", to: "2026-05-03", days: 365, total: 50 },
      ],
      total: { counts: [40, 50], per_30_days: [3.3, 4.1], change_pct: [null, 25] },
      kinds: [{ kind: "road", counts: [10, 15], per_30_days: [0.8, 1.2], change_pct: [null, 50], share_pct: [25, 30] }],
      gouvernorats: [
        { gouvernorat_code: 61, name_ar: "صفاقس", counts: [40, 50], per_30_days: [3.3, 4.1], change_pct: [null, 25], share_pct: [100, 100] },
      ],
      kind_defs: [ROAD],
    };
    const api = fakeApi({ sitesCompare: vi.fn(() => Promise.resolve(data)) });
    renderApp(at("/analytics/compare", <IncidentCountPage />), {
      api,
      auth: fakeAuth(MANAGER),
      lang: "ar",
      path: "/analytics/compare?p=2024-05-01..2025-05-03&p=2025-05-04..2026-05-03",
    });
    const byKind = await screen.findByRole("table", { name: "حسب نوع الحادث" });
    expect(within(byKind).getByText("حادث مرور")).toBeInTheDocument();
    expect(api.sitesCompare).toHaveBeenCalledWith(
      [
        { from: "2024-05-01", to: "2025-05-03" },
        { from: "2025-05-04", to: "2026-05-03" },
      ],
      null,
      [],
      expect.anything(),
    );
    expect(screen.getByRole("table", { name: "حسب الولاية" })).toBeInTheDocument();
    expect(screen.getAllByRole("group", { name: /الفترة/ })).toHaveLength(2);
    fireEvent.click(screen.getByRole("button", { name: "إضافة فترة" }));
    await waitFor(() => expect(screen.getAllByRole("group", { name: /الفترة/ })).toHaveLength(3));
    expect(screen.queryByRole("button", { name: "إضافة فترة" })).not.toBeInTheDocument();
  });
});

describe("incident sites rules", () => {
  it("reads the periods of the address, at most three, and falls back to two years", () => {
    const three = parsePeriods(new URLSearchParams("p=2024-01-01..2024-12-31&p=bad&p=2025-02-01..2025-01-01&p=2025-01-01..2025-12-31&p=2026-01-01..2026-02-01&p=2026-03-01..2026-04-01"));
    expect(three).toEqual([
      { from: "2024-01-01", to: "2024-12-31" },
      { from: "2025-01-01", to: "2025-12-31" },
      { from: "2026-01-01", to: "2026-02-01" },
    ]);
    expect(parsePeriods(new URLSearchParams(), new Date(2026, 10, 17))).toEqual([
      { from: "2025-01-01", to: "2025-12-31" },
      { from: "2026-01-01", to: "2026-11-17" },
    ]);
  });

  it("gives the season of a day and the periods of the presets", () => {
    expect(presetPeriod("season", new Date(2026, 10, 17))).toEqual({ from: "2026-09-01", to: "2026-11-17" });
    expect(presetPeriod("season", new Date(2026, 0, 10))).toEqual({ from: "2025-12-01", to: "2026-01-10" });
    expect(presetPeriod("week", new Date(2026, 10, 17))).toEqual({ from: "2026-11-11", to: "2026-11-17" });
  });

  it("checks the administrator's settings as the server does", () => {
    const ok = sitesSettingsOf({ kinds: [ROAD, FOREST] });
    expect(ok.radius_m).toBe(50);
    expect(checkSitesSettings(ok)).toBeNull();
    expect(checkSitesSettings({ ...ok, radius_m: 5 })).toBe("range");
    expect(checkSitesSettings({ ...ok, kinds: [ROAD, { ...ROAD, key: "road2" }] })).toBe("duplicateRule");
    expect(checkSitesSettings({ ...ok, kinds: [ROAD, { ...FOREST, key: "road" }] })).toBe("duplicateKey");
    expect(checkSitesSettings({ ...ok, kinds: [{ ...ROAD, names: { ...ROAD.names, fr: "" } }] })).toBe("name");
  });
});
