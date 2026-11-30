import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { CardRow, CardsBoard } from "../lib/fleetUpkeep";
import { fakeApi, fakeAuth, OPERATOR_CLAIMS, renderApp } from "../test/render";
import { FuelCardsView } from "./FuelCards";

// The Agilis cards (Yamen 2026-11-30): the main card's balance, each vehicle's card, its interventions and km.
const HEAD = { ...OPERATOR_CLAIMS, realm_access: { roles: ["ops_manager"] } };

function row(over: Partial<CardRow> = {}): CardRow {
  return {
    id: "v1",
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

  it("asks a national account for its gouvernorat", async () => {
    renderApp(<FuelCardsView gouvernorat={null} />, {
      api: fakeApi({}),
      auth: fakeAuth({ ...HEAD, scope_level: "national" }),
      lang: "en",
    });
    expect(await screen.findByText(/Pick a gouvernorat/)).toBeInTheDocument();
  });
});
