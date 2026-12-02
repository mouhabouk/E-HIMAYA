import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { LinkRow } from "../lib/sync";
import { fakeApi, fakeAuth, OPERATOR_CLAIMS, renderApp } from "../test/render";
import { SyncPage } from "./SyncPage";

const SYSADMIN = { ...OPERATOR_CLAIMS, realm_access: { roles: ["sysadmin"] }, scope_level: "national" };

const ROW: LinkRow = {
  kind: "shelter",
  id: "s1",
  name: "[SIM] ملجأ المدرسة",
  lat: 36.8,
  lon: 10.18,
  feature: null,
  suggestion: {
    id: "f1",
    name: "[SIM] مدرسة النور",
    layer: "schools",
    layer_name: { ar: "المدارس", fr: "Écoles", en: "Schools" },
    distance_m: 42.4,
  },
};

describe("SyncPage, link places (step 3)", () => {
  it("offers the nearest feature and links or sets it aside", async () => {
    const api = fakeApi({ syncLinks: vi.fn(() => Promise.resolve([ROW])) });
    renderApp(<SyncPage />, { api, auth: fakeAuth(SYSADMIN), lang: "en" });
    fireEvent.click(await screen.findByRole("tab", { name: "Link places" }));
    const row = await screen.findByTestId("sync-link-s1");
    expect(row).toHaveTextContent("[SIM] مدرسة النور · Schools · 42 m");
    expect(api.syncLinks).toHaveBeenCalledWith("shelter", "suggested", expect.anything());

    fireEvent.click(within(row).getByRole("button", { name: "Link" }));
    await waitFor(() => expect(api.setSyncLink).toHaveBeenCalledWith("shelter", "s1", "f1"));
    fireEvent.click(within(row).getByRole("button", { name: "Set aside" }));
    await waitFor(() => expect(api.dismissSyncLink).toHaveBeenCalledWith("shelter", "s1", "f1"));

    fireEvent.change(screen.getByLabelText("State"), { target: { value: "linked" } });
    await waitFor(() => expect(api.syncLinks).toHaveBeenCalledWith("shelter", "linked", expect.anything()));
  });
});
