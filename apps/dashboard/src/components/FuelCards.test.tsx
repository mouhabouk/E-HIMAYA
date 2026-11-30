import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type {
  CardRow,
  CardsBoard,
  CardsOverview,
  CardTotals,
  RankedVehicle,
} from "../lib/fleetUpkeep";
import { fakeApi, fakeAuth, OPERATOR_CLAIMS, renderApp } from "../test/render";
import { FuelCardsView } from "./FuelCards";

// The Agilis cards (Yamen 2026-11-30): the main card's balance, each vehicle's card, its interventions and km.
const HEAD = { ...OPERATOR_CLAIMS, realm_access: { roles: ["ops_manager"] } };

function row(over: Partial<CardRow> = {}): CardRow {
  return {
    id: "v1",
    card_no: "7000 1234 5678",
    code: "FPT-12",
    label: "شاحنة إطفاء [SIM]",
    kind: "fire_engine",
    unit_name: "وحدة صفاقس",
    fuel_type: "gasoil",
    tracked: true,
    followed: true,
    opening: 120,
    topups: 500,
    returns: 0,
    spent: 588,
    litres: 280,
    refuels: 4,
    closing: 32,
    interventions: 7,
    km_gps: 1240,
    km_written: 1300,
    state: "low",
    ...over,
  };
}

function board(over: Partial<CardsBoard> = {}): CardsBoard {
  return {
    gouvernorat_code: 61,
    start: "2026-11-01",
    end: "2026-11-30",
    kind: "month",
    main: { opening: 52000, loads: 0, topups: 500, returns: 0, closing: 51500 },
    rows: [row()],
    spent: 588,
    litres: 280,
    cards_balance: 32,
    interventions: 7,
    km_gps: 1240,
    km_written: 1300,
    months: [],
    low_dt: 50,
    ...over,
  };
}

describe("FuelCardsView", () => {
  it("shows each card's balance and tops a vehicle's card up", async () => {
    const api = fakeApi({
      fuelCards: vi.fn(() => Promise.resolve(board())),
      cardMoves: vi.fn(() => Promise.resolve([])),
      fleetSettings: vi.fn(() => Promise.reject(new Error("offline"))),
      topupCard: vi.fn(() =>
        Promise.resolve({
          id: "m1",
          kind: "topup" as const,
          resource_id: "v1",
          vehicle: "FPT-12",
          unit_name: "وحدة صفاقس",
          on_date: "2026-11-30",
          amount: 300,
          note: null,
          state: "active" as const,
          cancel_reason: null,
          created_by_name: null,
          created_at: "2026-11-30T10:00:00Z",
        }),
      ),
    });
    renderApp(<FuelCardsView gouvernorat={61} />, {
      api,
      auth: fakeAuth({
        ...HEAD,
        scope_level: "regional",
        gouvernorat_code: 61,
      }),
      lang: "en",
    });
    expect(await screen.findByText("Main card")).toBeInTheDocument();
    expect(
      screen.getByText("Remaining balance", { selector: ".kpi__label" }),
    ).toBeInTheDocument();
    const table = screen.getByRole("table");
    expect(within(table).getByText("Low balance")).toBeInTheDocument();
    expect(within(table).getByText("1,240")).toBeInTheDocument();
    fireEvent.click(within(table).getByRole("button", { name: "Top up" }));
    fireEvent.change(screen.getByLabelText("Amount (TND)"), {
      target: { value: "300" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() =>
      expect(api.topupCard).toHaveBeenCalledWith(
        expect.objectContaining({
          resource_id: "v1",
          kind: "topup",
          amount: 300,
        }),
      ),
    );
  });

  it("gives a national account the board of every directorate, its units and their vehicles", async () => {
    const totals: CardTotals = {
      vehicles: 1,
      followed: 1,
      low: 1,
      negative: 0,
      topups: 500,
      spent: 588,
      litres: 280,
      refuels: 4,
      cards_balance: 32,
      interventions: 7,
      km_gps: 1240,
      km_written: 1300,
      km: 1240,
      stops: 3,
      stop_hours: 2.5,
      stops_open: 1,
      repairs: 2,
      oil_changes: 1,
      oil_cost: 90,
      maintenance_cost: 400,
      total_cost: 1078,
      per_intervention: 84,
      per_100km: 47.419,
    };
    const main = {
      card_no: "9000 0000 01",
      opening: 52000,
      loads: 0,
      topups: 500,
      returns: 0,
      closing: 51500,
    };
    const unit = {
      ...totals,
      unit_id: "u1",
      unit_name: "وحدة صفاقس [SIM]",
      gouvernorat_code: 61,
    };
    const vehicle: RankedVehicle = {
      id: "v1",
      card_no: "7000 1234 5678",
      unit_id: "u1",
      topups: 500,
      code: "FPT-12",
      label: "شاحنة إطفاء [SIM]",
      kind: "fire_engine",
      unit_name: "وحدة صفاقس [SIM]",
      gouvernorat_code: 61,
      fuel_type: "gasoil",
      spent: 588,
      litres: 280,
      refuels: 4,
      closing: 32,
      interventions: 7,
      state: "low",
      km: 1240,
      stops: 3,
      repairs: 2,
      oil_changes: 1,
      oil_cost: 90,
      maintenance_cost: 400,
      per_intervention: 84,
      per_100km: 47.419,
    };
    const overview: CardsOverview = {
      start: "2026-11-01",
      end: "2026-11-30",
      kind: "month",
      total: { ...totals, main },
      directorates: [{ ...totals, gouvernorat_code: 61, main }],
      units: [unit],
      stats: {
        units_most: [unit],
        units_least: [unit],
        vehicles_most: [vehicle],
        vehicles_least: [vehicle],
        idle_vehicles: 0,
      },
      vehicles: [vehicle],
      months: [],
      low_dt: 50,
    };
    const api = fakeApi({
      cardsOverview: vi.fn(() => Promise.resolve(overview)),
    });
    renderApp(<FuelCardsView gouvernorat={null} />, {
      api,
      auth: fakeAuth({ ...HEAD, scope_level: "national" }),
      lang: "en",
    });
    expect(
      await screen.findByText("Agilis cards: general board"),
    ).toBeInTheDocument();
    expect(
      screen.getByText("Units that consumed the most"),
    ).toBeInTheDocument();
    // A unit opens its vehicles.
    fireEvent.click(screen.getByRole("button", { name: "وحدة صفاقس [SIM]" }));
    expect(
      await screen.findByText("Vehicles of وحدة صفاقس [SIM]"),
    ).toBeInTheDocument();
    // A vehicle is found by its card number, typed without its spaces.
    fireEvent.change(screen.getByLabelText("Search"), {
      target: { value: "700012345678" },
    });
    expect(await screen.findByText("Vehicles found (1)")).toBeInTheDocument();
    // Only the directorates ticked.
    fireEvent.click(
      await screen.findByRole("checkbox", { name: /Sfax|صفاقس/ }),
    );
    await waitFor(() =>
      expect(api.cardsOverview).toHaveBeenLastCalledWith(
        expect.anything(),
        [61],
        expect.anything(),
      ),
    );
  });
});
