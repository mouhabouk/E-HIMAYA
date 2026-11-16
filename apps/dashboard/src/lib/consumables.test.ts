import { describe, expect, it } from "vitest";
import { itemName, kitByFamily, type KitItem, type KitStateRow } from "./consumables";
import { odometerDistance, recordBody, timesOf } from "./missionRecord";

const row = (state: KitStateRow["state"], families: string[], ready = true): KitStateRow => ({
  vehicle_id: crypto.randomUUID(),
  state,
  short: state === "complete" ? 0 : 1,
  expiring: 0,
  families,
  ready,
});

describe("OS6 consumables", () => {
  it("counts the ready vehicles short of their kit per family", () => {
    const states = new Map(
      [row("short", ["fire"]), row("essential_short", ["fire", "rescue"]), row("complete", ["fire"]), row("short", ["fire"], false)].map(
        (r) => [r.vehicle_id, r],
      ),
    );
    expect(kitByFamily(states)).toEqual({ fire: { short: 1, essential: 1 }, rescue: { short: 0, essential: 1 } });
    expect(kitByFamily(null)).toEqual({});
  });

  it("names an item in the language shown, Arabic as the fallback", () => {
    const items = [{ key: "foam", name: { ar: "رغوة", fr: "Mousse" }, unit: { ar: "جركان" } } as unknown as KitItem];
    expect(itemName(items, "foam", "fr")).toBe("Mousse");
    expect(itemName(items, "foam", "en")).toBe("رغوة");
    expect(itemName(items, "gloves", "ar")).toBe("gloves");
  });

  it("computes the distance and sends only the odometer readings that changed", () => {
    expect(odometerDistance(12_000, 12_034)).toBe(34);
    expect(odometerDistance(12_000, null)).toBeNull();
    const t = timesOf({ created_at: "2026-07-15T10:00:00Z", en_route_at: null, on_scene_at: null, left_scene_at: null, at_hospital_at: null, available_at: null, back_at_unit_at: null });
    const body = recordBody(t, t, { before: 4, after: 4 }, { before: {}, after: {} }, "", undefined, {
      before: [12_000, null],
      after: [12_000, 12_034],
    });
    expect(body).toEqual({ odo_end_km: 12_034 });
  });
});
