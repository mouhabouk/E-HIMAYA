import { QueryClient } from "@tanstack/react-query";
import { describe, expect, it, vi } from "vitest";
import {
  applySyncItems,
  checkSyncSettings,
  DEFAULT_SYNC,
  everyS,
  SYNC_KINDS,
  syncSettingsOf,
  type SyncItem,
} from "./sync";

const item = (kind: string, id: string): SyncItem => ({
  source: "journal",
  seq: 1,
  kind,
  id,
  op: "U",
  layer: null,
  gouvernorat_code: 11,
  at: "2026-11-17T10:00:00Z",
  by: "Mapping team",
  fields: ["name"],
});

describe("data sync settings", () => {
  it("fills what is missing or out of range with the defaults", () => {
    const s = syncSettingsOf({ default_s: 2, surfaces: { portal: { mode: "live", every_s: 30, on: false } } });
    expect(s.default_s).toBe(20);
    expect(s.surfaces.portal).toEqual({ mode: "live", every_s: 30, on: false });
    expect(s.surfaces.dashboard).toEqual(DEFAULT_SYNC.surfaces.dashboard);
    expect(everyS(s, "staff_app")).toBe(20);
    expect(everyS(s, "portal")).toBe(30);
  });

  it("refuses a period or a number of days the server would refuse", () => {
    expect(checkSyncSettings(DEFAULT_SYNC)).toBeNull();
    expect(checkSyncSettings({ ...DEFAULT_SYNC, default_s: 3 })).toBe("period");
    expect(checkSyncSettings({ ...DEFAULT_SYNC, resurvey_days: 400 })).toBe("days");
  });
});

describe("applySyncItems", () => {
  it("marks stale each query root once, and the history of each card", () => {
    const qc = new QueryClient();
    const spy = vi.spyOn(qc, "invalidateQueries").mockResolvedValue();
    applySyncItems(qc, [item("layer_feature", "a"), item("layer_feature", "b"), item("org", "o")]);
    const keys = spy.mock.calls.map(([f]) => JSON.stringify(f?.queryKey));
    expect(keys.filter((k) => k === '["layers"]')).toHaveLength(1);
    expect(keys).toContain('["orgs-map"]');
    expect(keys).toContain('["sync","history","layer_feature","a"]');
    expect(keys).toContain('["sync","history","org","o"]');
  });

  it("refreshes every surface of a shared card: a hospital's capacity, a setting, the grants", () => {
    const qc = new QueryClient();
    const spy = vi.spyOn(qc, "invalidateQueries").mockResolvedValue();
    applySyncItems(qc, [item("hospital", "h"), item("setting", "sync.data"), item("features", "r")]);
    const keys = spy.mock.calls.map(([f]) => JSON.stringify(f?.queryKey));
    expect(keys).toEqual(
      expect.arrayContaining(['["hospital-capacity-map"]', '["platform-settings"]', '["features"]', '["incident-hospitals"]']),
    );
  });

  it("follows a kind no screen named yet by reloading what is on screen (programme.securing tomorrow)", () => {
    const qc = new QueryClient();
    const spy = vi.spyOn(qc, "invalidateQueries").mockResolvedValue();
    applySyncItems(qc, [item("programme.securing", "s"), item("org", "o")]);
    expect(spy).toHaveBeenCalledTimes(1);
    expect(spy.mock.calls[0]?.[0]).toEqual({ refetchType: "active" });
  });

  it("names every kind the server names (the preventive-presence programme, the PAR board, the centre screen)", () => {
    for (const kind of ["programme_point", "par", "display", "roster", "unit_log", "stock", "guide", "tips"]) {
      expect(SYNC_KINDS).toContain(kind);
    }
  });
});
