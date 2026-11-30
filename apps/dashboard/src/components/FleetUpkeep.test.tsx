import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { OilRow, Voucher } from "../lib/fleetUpkeep";
import { fakeApi, fakeAuth, OPERATOR_CLAIMS, renderApp } from "../test/render";
import { FleetPage } from "../pages/FleetPage";

// OS11 package B: the oil follow-up and the fuel vouchers of a directorate.
const HEAD = { ...OPERATOR_CLAIMS, realm_access: { roles: ["ops_manager"] } };

function oilRow(over: Partial<OilRow> = {}): OilRow {
  return {
    id: "v-1",
    label: "AMB-1",
    code: "SF-01",
    kind: "ambulance",
    profile: "car",
    unit_name: "Unité Sfax Ville",
    gouvernorat_code: 61,
    tracked: true,
    corrected: true,
    odometer_km: 12_000,
    plan_km: 8000,
    registered: true,
    last_on: "2026-06-01",
    last_km: 4500,
    since_km: 7500,
    left_km: 500,
    days_left: 9,
    state: "due",
    next_reminder_km: 400,
    over_since: null,
    central: false,
    read_on: null,
    reading_old: false,
    location: { lat: 34.74, lon: 10.76, at_unit: false },
    ...over,
  };
}

function voucher(over: Partial<Voucher> = {}): Voucher {
  return {
    id: "vo-1",
    number: "J-2026-0007",
    gouvernorat_code: 61,
    resource_id: "v-1",
    label: "AMB-1",
    code: "SF-01",
    kind: "ambulance",
    unit_name: "Unité Sfax Ville",
    litres: 40,
    fuel_type: "gasoil",
    issued_on: "2026-11-18",
    issued_by_name: "Chef de salle",
    state: "issued",
    used_on: null,
    litres_given: null,
    odometer_km: null,
    cost: null,
    station: null,
    used_by_name: null,
    cancel_reason: null,
    ...over,
  };
}

describe("FleetPage, OS11 package B", () => {
  it("shows the oil left, the next reminder and the corrected badge, and records a change", async () => {
    const api = fakeApi({
      fleetVehicles: vi.fn(() => Promise.resolve({ items: [], can_edit: false, can_set_state: true, can_maintain: false })),
      oilBoard: vi.fn(() => Promise.resolve([oilRow(), oilRow({ id: "v-2", label: "FPT-2", code: "SF-02", state: "over", left_km: -100, next_reminder_km: null, corrected: false })])),
      recordOil: vi.fn(() => Promise.resolve({ id: "c-1" } as never)),
    });
    renderApp(<FleetPage view="oil" />, { api, auth: fakeAuth(HEAD), lang: "fr" });
    const row = (await screen.findByText(/SF-01 · AMB-1/)).closest("tr");
    expect(row).not.toBeNull();
    const cells = within(row as HTMLElement);
    expect(cells.getByText("Rappel")).toBeInTheDocument();
    expect(cells.getByText("Corrigé")).toBeInTheDocument();
    expect(cells.getByText(/Prochain rappel à 400 km/)).toBeInTheDocument();
    fireEvent.click(cells.getByRole("button", { name: "Saisir une vidange" }));
    fireEvent.click(await screen.findByRole("button", { name: "Enregistrer" }));
    await waitFor(() => expect(api.recordOil).toHaveBeenCalledWith("v-1", expect.objectContaining({ odometer_km: 12_000, plan_km: 8000 })));
  });

  it("lists the vouchers with their states and refuses nothing silently", async () => {
    const api = fakeApi({
      fleetVehicles: vi.fn(() => Promise.resolve({ items: [], can_edit: false, can_set_state: true, can_maintain: false })),
      vouchers: vi.fn(() =>
        Promise.resolve([voucher(), voucher({ id: "vo-2", number: "J-2026-0003", state: "late" }), voucher({ id: "vo-3", number: "J-2026-0001", state: "used", used_on: "2026-11-10", litres_given: 38, cost: 83.79 })]),
      ),
    });
    renderApp(<FleetPage view="vouchers" />, { api, auth: fakeAuth(HEAD), lang: "fr" });
    expect(await screen.findByText("J-2026-0007")).toBeInTheDocument();
    const late = (screen.getByText("J-2026-0003").closest("tr")) as HTMLElement;
    expect(within(late).getByText("En retard")).toBeInTheDocument();
    expect(within(late).getByRole("button", { name: "Saisir le plein" })).toBeInTheDocument();
    const used = (screen.getByText("J-2026-0001").closest("tr")) as HTMLElement;
    expect(within(used).queryByRole("button", { name: "Saisir le plein" })).toBeNull();
    expect(screen.getByRole("button", { name: "Émettre un bon" })).toBeInTheDocument();
  });
});
