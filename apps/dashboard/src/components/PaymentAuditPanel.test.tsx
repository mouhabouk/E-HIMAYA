import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { fakeApi, fakeAuth, renderApp } from "../test/render";
import type { PaymentAudit, PaymentAuditRow } from "../lib/streamsApi";
import { CameraPricesCard, checkPrices } from "./CameraPricesCard";
import { PaymentAuditPanel } from "./PaymentAuditPanel";

const INSPECTOR = {
  sub: "u-7",
  name: "Inspection",
  realm_access: { roles: ["inspector_general"] },
  scope_level: "national",
};

function row(overrides: Partial<PaymentAuditRow> = {}): PaymentAuditRow {
  return {
    id: "p-1",
    created_at: "2026-11-14T10:00:00Z",
    paid_at: "2026-11-14T10:02:00Z",
    org_id: "o-1",
    org_name: "Usine Sfax",
    org_identifier: "1234567A",
    gouvernorat_code: 61,
    gouvernorat_name: "صفاقس",
    request_id: "r-1",
    request_state: "approved",
    devices: 2,
    bridge: false,
    months: [12],
    provider: "clictopay",
    provider_ref: "ord-77",
    amount_millimes: 90_000,
    state: "paid",
    amount_matches: true,
    issued: true,
    flags: [],
    ...overrides,
  };
}

function audit(items: PaymentAuditRow[]): PaymentAudit {
  return {
    date_from: "2026-10-15",
    date_to: "2026-11-14",
    items,
    totals: {
      created: { count: 0, millimes: 0 },
      paid: { count: 1, millimes: 90_000 },
      failed: { count: 0, millimes: 0 },
      cancelled: { count: 0, millimes: 0 },
      refund_due: { count: 1, millimes: 25_000 },
      refunded: { count: 0, millimes: 0 },
    },
    flagged: 1,
    truncated: false,
    prices: { tiers: [{ devices: 1, year_tnd: 50 }, { devices: 2, year_tnd: 90 }], extra_device_year_tnd: 40 },
    prices_updated_by: "Admin",
    prices_updated_at: "2026-11-10T08:00:00Z",
    price_changes: [
      {
        at: "2026-11-10T08:00:00Z",
        actor: "staff:admin",
        reason: "قرار الإدارة",
        before: { tiers: [{ devices: 1, year_tnd: 45 }], extra_device_year_tnd: 40 },
        after: { tiers: [{ devices: 1, year_tnd: 50 }], extra_device_year_tnd: 40 },
      },
    ],
  };
}

describe("PaymentAuditPanel (Yamen 2026-11-15)", () => {
  it("stays away for a role the system administrator did not name", async () => {
    const api = fakeApi();
    renderApp(<PaymentAuditPanel gouvernorat={null} />, { api });
    await waitFor(() => expect(api.paymentAudit).toHaveBeenCalled());
    await new Promise((r) => setTimeout(r, 20));
    expect(screen.queryByTestId("payment-audit")).toBeNull();
  });

  it("lists the payments with their checks and prices, exports, and records a refund", async () => {
    const due = row({ id: "p-2", state: "refund_due", issued: false, request_state: "cancelled", flags: ["refund_due"], amount_millimes: 25_000, months: [6], devices: 1 });
    const api = fakeApi({
      paymentAudit: vi.fn(() => Promise.resolve(audit([row(), due]))),
      paymentAuditExport: vi.fn(() => Promise.resolve({ blob: new Blob(["x"]), filename: "a.xlsx" })),
      markPaymentRefunded: vi.fn(() => Promise.resolve({ ...due, state: "refunded" as const, flags: [] })),
    });
    const createObjectURL = vi.fn(() => "blob:x");
    vi.stubGlobal("URL", Object.assign(URL, { createObjectURL, revokeObjectURL: vi.fn() }));
    renderApp(<PaymentAuditPanel gouvernorat={null} />, { api, auth: fakeAuth(INSPECTOR), lang: "fr" });
    const panel = await screen.findByTestId("payment-audit");
    expect(within(panel).getByText(/2 appareil\(s\), un an/)).toBeTruthy();
    expect(within(panel).getByText("Conforme")).toBeTruthy();
    const dueRow = within(panel).getByTestId("payment-audit-p-2");
    expect(within(dueRow).getAllByText("À rembourser").length).toBeGreaterThan(0);

    fireEvent.click(within(panel).getByRole("button", { name: "Exporter en Excel" }));
    await waitFor(() => expect(api.paymentAuditExport).toHaveBeenCalledWith("xlsx", expect.any(Object), null));

    fireEvent.click(within(dueRow).getByRole("button", { name: "Enregistrer le remboursement" }));
    fireEvent.change(within(dueRow).getByPlaceholderText("Référence du remboursement chez le prestataire"), {
      target: { value: "RB-5521" },
    });
    fireEvent.click(within(dueRow).getByRole("button", { name: "Enregistrer" }));
    await waitFor(() => expect(api.markPaymentRefunded).toHaveBeenCalledWith("p-2", "RB-5521"));
  });
});

describe("CameraPricesCard", () => {
  it("checks the grid before it is sent", () => {
    expect(checkPrices([{ devices: "1", price: "50" }, { devices: "2", price: "90" }], "40")).toBeNull();
    expect(checkPrices([{ devices: "2", price: "90" }, { devices: "1", price: "50" }], "40")).toBe("order");
    expect(checkPrices([{ devices: "51", price: "50" }], "40")).toBe("devices");
    expect(checkPrices([{ devices: "1", price: "" }], "40")).toBe("amount");
    expect(checkPrices([], "40")).toBe("empty");
    expect(checkPrices([{ devices: "1", price: "50" }], "40", "")).toBe("amount");
  });

  it("shows the price list for the system administrator", () => {
    renderApp(
      <CameraPricesCard
        setting={{
          key: "orgs.camera_prices",
          value: { tiers: [{ devices: 1, year_tnd: 50 }], extra_device_year_tnd: 40 },
          version: 0,
          editable: true,
          updated_by: null,
          updated_by_name: null,
          updated_at: null,
        } as never}
      />,
      { auth: fakeAuth({ sub: "u-1", realm_access: { roles: ["sysadmin"] }, scope_level: "national" }) },
    );
    const card = screen.getByTestId("camera-prices");
    // One tier (devices, price), the extra device and the bridge.
    expect(within(card).getAllByRole("spinbutton").length).toBe(4);
    expect(within(card).getByLabelText("الجسر، مرة واحدة مع أول اقتناء (د.ت)")).toHaveValue(0);
    fireEvent.click(within(card).getByRole("button", { name: "إضافة سطر" }));
    expect(within(card).getAllByRole("spinbutton").length).toBe(6);
  });
});
