import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { Stop, StopSummaryRow } from "../lib/stops";
import { fakeApi, fakeAuth, OPERATOR_CLAIMS, renderApp } from "../test/render";
import { FleetPage } from "../pages/FleetPage";

// Stops outside the stations: a directorate's room reads the summary, the stops to verify, and reviews one.
const HEAD = { ...OPERATOR_CLAIMS, realm_access: { roles: ["ops_manager"] } };

function stop(over: Partial<Stop> = {}): Stop {
  return {
    id: "s-1",
    resource_id: "v-1",
    code: "50761",
    label: "FPT-1",
    kind: "fire_engine",
    unit_name: "Unité Bir Ali",
    gouvernorat_code: 61,
    started_at: "2026-11-12T14:40:00Z",
    ended_at: "2026-11-12T15:25:00Z",
    minutes: 45,
    lat: 34.74,
    lon: 10.2,
    site_m: 4200,
    klass: "probable",
    state: "open",
    incident_id: null,
    nearby_incident_id: "i-9",
    incident_category: "fire",
    incident_opened_at: "2026-11-12T14:20:00Z",
    reason: null,
    note: null,
    reviewed_by_name: null,
    reviewed_at: null,
    ...over,
  };
}

function row(over: Partial<StopSummaryRow> = {}): StopSummaryRow {
  return {
    id: "v-1",
    code: "50761",
    label: "FPT-1",
    kind: "fire_engine",
    unit_name: "Unité Bir Ali",
    gouvernorat_code: 61,
    stops: 20,
    hours: 6.1,
    open: 12,
    recorded: 7,
    reviewed: 1,
    interventions: 1,
    ratio: 20,
    tone: "red",
    ...over,
  };
}

describe("FleetPage, stops outside the stations", () => {
  it("sets the stops against the recorded interventions and reviews one with the intervention recorded nearby", async () => {
    const api = fakeApi({
      fleetVehicles: vi.fn(() => Promise.resolve({ items: [], can_edit: false, can_set_state: true, can_maintain: false })),
      stopSummary: vi.fn(() =>
        Promise.resolve({ rows: [row(), row({ id: "v-2", code: "50726", stops: 9, open: 0, interventions: 7, ratio: 1.3, tone: "green" })], tracked: 2, vehicles: 41, stops: 29, hours: 9.9, open: 12, interventions: 8, ratio: 3.6 }),
      ),
      stops: vi.fn(() => Promise.resolve([stop(), stop({ id: "s-2", state: "recorded", incident_id: "i-1", nearby_incident_id: null })])),
      stopCandidates: vi.fn(() => Promise.resolve([{ id: "i-9", category: "fire", status: "closed", opened_at: "2026-11-12T14:20:00Z", distance_m: 120 }])),
      reviewStop: vi.fn(() => Promise.resolve(stop({ state: "intervention" }))),
    });
    renderApp(<FleetPage view="stops" />, { api, auth: fakeAuth(HEAD), lang: "fr" });
    expect(await screen.findByText(/Pour vérification seulement : aucun arrêt/)).toBeInTheDocument();
    const red = (await screen.findByRole("link", { name: "50761 · FPT-1" })).closest("tr") as HTMLElement;
    expect(within(red).getByText("À vérifier (plus que l'enregistré)")).toBeInTheDocument();
    const green = screen.getByRole("link", { name: "50726 · FPT-1" }).closest("tr") as HTMLElement;
    expect(within(green).getByText("Cohérent")).toBeInTheDocument();
    expect(screen.getByText("2 sur 41", { selector: ".kpi__value" })).toBeInTheDocument();

    const rows = screen.getAllByRole("button", { name: "Vérifier" });
    expect(rows).toHaveLength(1);
    fireEvent.click(rows[0] as HTMLElement);
    expect(await screen.findByText(/120 m/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Enregistrer" }));
    await waitFor(() => expect(api.reviewStop).toHaveBeenCalledWith("s-1", expect.objectContaining({ outcome: "intervention", incident_id: "i-9" })));
  });
});
