import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { FuelMonth } from "../lib/fleetUpkeep";
import { fakeApi, fakeAuth, OPERATOR_CLAIMS, renderApp } from "../test/render";
import { FuelMonthView } from "./FuelMonth";

// The official report of a fuel (Yamen 2026-11-30, «تقرير استهلاك غازوال 50 مارس.xlsx»): printed or opened as its
// workbook from the fuel month; its number, notes and signatures typed there.
const HEAD = { ...OPERATOR_CLAIMS, realm_access: { roles: ["ops_manager"] } };

function month(over: Partial<FuelMonth> = {}): FuelMonth {
  return {
    gouvernorat_code: 61,
    month: "2026-03-01",
    state: "open",
    price: 2.205,
    carry_in: 2505.4,
    carry_in_typed: true,
    allocation: 12929.6,
    extra: 0,
    agilis_balance: null,
    gap_reason: null,
    litres: 0,
    consumed: 0,
    remaining: 15435,
    agilis_gap: null,
    blockers: [],
    previous_open: false,
    closed_at: null,
    closed_by_name: null,
    gap_pct: 20,
    coverage_pct: 90,
    lines: [],
    fuels: [{ fuel_type: "gasoil_50", price: 2.565, litres: 0, cost: 0 }],
    report_no: null,
    notes: null,
    signatories: [
      { title: "رئيس مكتب المحروقات", name: "" },
      { title: "المدير الجهوي", name: "" },
    ],
    ...over,
  };
}

describe("FuelMonthView, the official report", () => {
  it("prints the report of a fuel and keeps its number, notes and signatures", async () => {
    const blob = new Blob(["%PDF"], { type: "application/pdf" });
    const api = fakeApi({
      fuelMonth: vi.fn(() => Promise.resolve(month())),
      fleetSettings: vi.fn(() => Promise.reject(new Error("offline"))),
      fuelReport: vi.fn(() => Promise.resolve({ blob, filename: "fuel-report-gasoil_50-2026-03.pdf" })),
      saveFuelBudget: vi.fn(() => Promise.resolve(month({ report_no: "33" }))),
    });
    URL.createObjectURL = vi.fn(() => "blob:x");
    URL.revokeObjectURL = vi.fn();
    renderApp(<FuelMonthView gouvernorat={61} />, { api, auth: fakeAuth({ ...HEAD, scope_level: "regional", gouvernorat_code: 61 }), lang: "fr" });
    expect(await screen.findByText("Rapport officiel : tableau de consommation du carburant")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Imprimer (PDF)" }));
    await waitFor(() => expect(api.fuelReport).toHaveBeenCalledWith(expect.stringMatching(/^\d{4}-\d{2}$/), 61, "gasoil_50", "pdf"));

    fireEvent.change(screen.getByLabelText("Numéro du rapport"), { target: { value: "33" } });
    fireEvent.change(screen.getAllByLabelText("Nom")[1] as HTMLElement, { target: { value: "العميد [SIM]" } });
    fireEvent.click(screen.getAllByRole("button", { name: "Enregistrer" }).at(-1) as HTMLElement);
    await waitFor(() =>
      expect(api.saveFuelBudget).toHaveBeenCalledWith(
        expect.objectContaining({
          report_no: "33",
          signatories: [
            { title: "رئيس مكتب المحروقات", name: "" },
            { title: "المدير الجهوي", name: "العميد [SIM]" },
          ],
        }),
      ),
    );
  });
});
