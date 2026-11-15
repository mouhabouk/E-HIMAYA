import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { LEVEL_COLOURS, zoneShapes, type ReadinessOverview, type ReadinessProposal, type ZonesLayer } from "../lib/fireReadiness";
import { fakeApi, fakeAuth, renderApp } from "../test/render";
import { FireReadinessPage } from "./FireReadinessPage";

const HEAD = { sub: "h-1", name: "Hela Head", realm_access: { roles: ["ops_manager"] }, gouvernorat_code: "32" };
const ROOM = { sub: "o-1", name: "Omar Room", realm_access: { roles: ["operator"] }, gouvernorat_code: "32" };

const TEXT = (s: string) => ({ ar: s, fr: s, en: s });
const ROW = Object.fromEntries(
  ["towers", "patrols", "teams", "burning", "shift", "citizens", "neighbours"].map((k) => [k, TEXT(`${k} x`)]),
);

function proposal(over: Partial<ReadinessProposal> = {}): ReadinessProposal {
  return {
    id: "p-1",
    gouvernorat_code: 32,
    day: "2026-07-15",
    computed_at: "2026-07-15T05:40:00Z",
    levels: [5, 4, 3],
    status: "pending",
    zones: [
      {
        delegation_id: 3201,
        name: { ar: "عين دراهم", fr: "Aïn Draham", en: "Ain Draham" },
        forest_km2: 530.3,
        levels: [5, 4, 3],
        fwi: [41.2, 33.0, 20.1],
        rank: [98, 93, 80],
        why: ["percentile", "percentile", "percentile"],
        percentiles: { "50": 12, "75": 20, "90": 28, "97": 36 },
        history_simulated: true,
        decided: null,
      },
      {
        delegation_id: 3209,
        name: { ar: "طبرقة", fr: "Tabarka", en: "Tabarka" },
        forest_km2: 49.6,
        levels: [3, 3, 2],
        fwi: [22.0, 21.0, 9.0],
        rank: [82, 80, 60],
        why: ["percentile", "percentile", "low_cap"],
        percentiles: null,
        history_simulated: false,
        decided: null,
      },
    ],
    decided_levels: null,
    reason: null,
    decided_by_name: null,
    decided_at: null,
    reminded_at: null,
    schedule_items: 0,
    simulated: true,
    can_decide: true,
    axis_suggested: false,
    earlier: [],
    ...over,
  };
}

function overview(p: ReadinessProposal[]): ReadinessOverview {
  return {
    day: "2026-07-15",
    in_season: true,
    actions: Object.fromEntries(["1", "2", "3", "4", "5"].map((n) => [n, ROW])) as ReadinessOverview["actions"],
    actions_simulated: true,
    compute_after: "06:30",
    remind_at: "09:00",
    proposals: p,
    climate_points: 12,
    climate_simulated: true,
  };
}

function setup(claims: Record<string, unknown>, p = proposal()) {
  const api = fakeApi({
    fireReadiness: vi.fn(() => Promise.resolve(overview([p]))),
    decideFireReadiness: vi.fn(() =>
      Promise.resolve({ proposal: { ...p, status: "accepted" as const }, schedule: "added" as const, schedule_items: 6, cancelled_items: 0 }),
    ),
  });
  return renderApp(<FireReadinessPage />, { api, auth: fakeAuth(claims), lang: "fr", path: "/weather/suggestions/readiness" });
}

describe("FireReadinessPage (OS13)", () => {
  it("shows the proposal of the gouvernorat with its zones, the [SIM] marks and the action table", async () => {
    setup(ROOM, proposal({ can_decide: false }));
    expect(await screen.findByText("Aïn Draham")).toBeInTheDocument();
    expect(screen.getByText("Tabarka")).toBeInTheDocument();
    expect(screen.getAllByText("Niveau 5 · Préparation maximale").length).toBeGreaterThan(0);
    expect(screen.getByText("Au-dessus de 98 % des jours du mois")).toBeInTheDocument();
    expect(screen.getByText(/Ce tableau est une proposition \[SIM\]/)).toBeInTheDocument();
    expect(screen.getByRole("note")).toBeInTheDocument();
    // An operator reads but does not decide (the API says so per proposal).
    expect(screen.queryByRole("button", { name: "Accepter" })).not.toBeInTheDocument();
  });

  it("lets the room head accept, and asks a reason to refuse", async () => {
    const { api } = setup(HEAD);
    fireEvent.click(await screen.findByRole("button", { name: "Refuser" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirmer le refus" }));
    expect(api.decideFireReadiness).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Annuler" }));
    fireEvent.click(screen.getByRole("button", { name: "Accepter" }));
    await waitFor(() => expect(api.decideFireReadiness).toHaveBeenCalledWith("p-1", { decision: "accept" }));
  });

  it("edits the level of one zone with a reason", async () => {
    const { api } = setup(HEAD);
    fireEvent.click(await screen.findByRole("button", { name: "Modifier" }));
    const legend = screen.getByText("Niveau retenu de chaque zone aujourd'hui");
    const fieldset = legend.closest("fieldset");
    if (!fieldset) throw new Error("no fieldset");
    const [first] = within(fieldset).getAllByRole("combobox");
    if (!first) throw new Error("no select");
    fireEvent.change(first, { target: { value: "4" } });
    fireEvent.change(screen.getByLabelText("Motif de la modification"), { target: { value: "[SIM] vent du sud attendu" } });
    fireEvent.click(screen.getByRole("button", { name: "Valider la modification" }));
    await waitFor(() =>
      expect(api.decideFireReadiness).toHaveBeenCalledWith("p-1", {
        decision: "edit",
        reason: "[SIM] vent du sud attendu",
        levels: { "3201": 4 },
      }),
    );
  });

  it("suggests a crisis axis when two zones are at level 5", async () => {
    setup(ROOM, proposal({ axis_suggested: true }));
    expect(await screen.findByRole("link", { name: "Axes de crise" })).toHaveAttribute("href", "/axes");
  });
});

describe("zoneShapes", () => {
  it("colours each zone by its level and links its marker to the zone", () => {
    const layer: ZonesLayer = {
      type: "FeatureCollection",
      day: "2026-07-15",
      simulated: true,
      features: [
        {
          type: "Feature",
          id: 3201,
          geometry: { type: "Polygon", coordinates: [[[8.7, 36.7], [8.9, 36.7], [8.9, 36.9], [8.7, 36.7]]] },
          properties: {
            delegation_id: 3201,
            gouvernorat_code: 32,
            name: TEXT("Aïn Draham"),
            forest_km2: 530.3,
            level: 5,
            computed: 4,
            fwi: 41.2,
            rank: 98,
            why: "percentile",
            status: "edited",
            proposal_id: "p-1",
            label: [8.8, 36.78],
          },
        },
      ],
    };
    const { polygons, pois } = zoneShapes(layer, (p) => p.name.fr, () => "x");
    expect(polygons).toHaveLength(1);
    expect(polygons[0]?.colour).toBe(LEVEL_COLOURS[5]);
    expect(polygons[0]?.tone).toBe("high");
    expect(pois[0]?.href).toBe("/weather/suggestions/readiness?zone=3201");
  });
});
