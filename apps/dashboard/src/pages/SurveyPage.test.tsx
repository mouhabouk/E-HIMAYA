// covers: FS1 field survey (Yamen 2026-11-16): the administrator's layers, the kinds and their radius, every delete
// asks first, and the mapping team sees only the layers lent to it.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { Overview, SurveyLayer } from "../lib/survey";
import type { StaffApi } from "../lib/staffApi";
import { fakeApi, fakeAuth, OPERATOR_CLAIMS, renderApp } from "../test/render";
import { SurveyPage } from "./SurveyPage";

const SYSADMIN = { ...OPERATOR_CLAIMS, realm_access: { roles: ["sysadmin"] }, scope_level: "national" };

function layer(extra: Partial<SurveyLayer> = {}): SurveyLayer {
  return {
    id: "s1",
    key: "hotels_2026",
    name: "النزل",
    one: "نزل",
    colour: "#1565C0",
    icon: "pin",
    radius_m: 20,
    accuracy_m: 30,
    area: [],
    campaign: "2026",
    fields: [],
    source_layer_key: null,
    target_layer_key: null,
    map_status: null,
    team: [],
    team_can_delete: false,
    can_delete: true,
    status: "open",
    published_version: 0,
    published_at: null,
    published_by_name: null,
    counts: { proposed: 3, approved: 2, rejected: 0, conflicts: 1, captures: 7 },
    can_manage: true,
    ...extra,
  };
}

function overview(extra: Partial<Overview> = {}): Overview {
  return {
    layers: [layer()],
    groups: [],
    presets: [
      { key: "hotels", name: "النزل", radius_m: 20, fields: [], builtin: true, updated_by_name: null },
      { key: "wells", name: "الآبار", radius_m: 25, fields: [], builtin: false, updated_by_name: "Admin" },
    ],
    can_manage: true,
    ...extra,
  };
}

function api(o: Overview, extra: Partial<StaffApi["survey"]> = {}) {
  const base = fakeApi();
  return fakeApi({ survey: { ...base.survey, overview: vi.fn(() => Promise.resolve(o)), ...extra } });
}

describe("SurveyPage", () => {
  it("lists the layers and the kinds with their merge radius", async () => {
    renderApp(<SurveyPage />, { api: api(overview()), auth: fakeAuth(SYSADMIN), lang: "ar" });
    const rows = await screen.findAllByRole("row");
    expect(rows.some((r) => r.textContent.includes("النزل") && r.textContent.includes("20"))).toBe(true);
    expect(screen.getAllByText("الآبار").length).toBeGreaterThan(0);
    expect(screen.getByRole("tab", { name: "التكليف" })).toBeInTheDocument();
  });

  it("asks before deleting a kind", async () => {
    const deletePreset = vi.fn((_key: string) => Promise.resolve([]));
    renderApp(<SurveyPage />, { api: api(overview(), { deletePreset }), auth: fakeAuth(SYSADMIN), lang: "ar" });
    fireEvent.click(await screen.findByRole("button", { name: "حذف" }));
    expect(deletePreset).not.toHaveBeenCalled();
    const dialog = screen.getByRole("alertdialog");
    expect(dialog).toHaveTextContent("حذف النوع «الآبار»؟");
    fireEvent.click(within(dialog).getByRole("button", { name: "حذف" }));
    await waitFor(() => expect(deletePreset).toHaveBeenCalledWith("wells"));
  });

  it("shows the mapping team only the tabs lent to it", async () => {
    const o = overview({ can_manage: false, layers: [layer({ can_manage: false })] });
    renderApp(<SurveyPage />, { api: api(o), auth: fakeAuth(OPERATOR_CLAIMS), lang: "ar" });
    expect(await screen.findByRole("tab", { name: "الخريطة" })).toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: "التكليف" })).toBeNull();
    expect(screen.queryByRole("tab", { name: "الطبقات" })).toBeNull();
  });
});
