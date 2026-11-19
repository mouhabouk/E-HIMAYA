// covers: OS26 (additions/41-field-map): the shared intervention field map in the incident file. The commander draws a
// symbol by clicking the map, the measure tool, the frozen map of a closed intervention, the hot-zone alert naming the
// roll call, and the measures computed in the browser.
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { FieldMap, FieldSymbol } from "../lib/fieldDrawing";
import { areaM2, compass, distanceM, geometryOf, replayAt, walkMinutes } from "../lib/fieldDrawing";
import { fakeApi, fakeAuth, renderApp } from "../test/render";
import { FieldMapPanel } from "./FieldMapPanel";

// The canvas is maplibre (no WebGL in the tests): a stand-in that clicks a fixed position.
vi.mock("./FieldMapCanvas", () => ({
  FieldMapCanvas: ({ onPick, ariaLabel }: { onPick?: (lon: number, lat: number) => void; ariaLabel: string }) => (
    <div role="region" aria-label={ariaLabel}>
      <button type="button" onClick={() => onPick?.(10.76, 34.74)}>
        pick
      </button>
    </div>
  ),
}));

const sym = (key: string, name: string, shape: FieldSymbol["shape"], extra: Partial<FieldSymbol> = {}): FieldSymbol => ({
  key,
  name_ar: name,
  name_fr: name,
  name_en: name,
  colour: "#1e3a8a",
  shape,
  counted: false,
  hot: false,
  position: 10,
  active: true,
  ...extra,
});

function fieldMap(extra: Partial<FieldMap> = {}, incident: Partial<FieldMap["incident"]> = {}): FieldMap {
  return {
    incident: {
      id: "inc-1",
      title: "حريق مستودع",
      category: "fire",
      status: "open",
      gouvernorat_code: null,
      centroid: { lat: 34.74, lon: 10.76 },
      closed_at: null,
      frozen: false,
      ...incident,
    },
    symbols: [
      sym("command_post", "مركز القيادة المتقدّم", "point"),
      sym("hot_zone", "منطقة خطر ساخنة", "area", { hot: true, colour: "#b91c1c" }),
      sym("casualty", "مصاب", "point", { counted: true }),
    ],
    drawings: [],
    alerts: [],
    warnings: [],
    vehicles: null,
    teams: null,
    can_draw: true,
    can_propose: true,
    at: "2026-11-19T08:00:00Z",
    ...extra,
  };
}

const COMMANDER = { sub: "u-2", name: "Commander", realm_access: { roles: ["field_commander"] }, gouvernorat_code: "61" };

describe("FieldMapPanel", () => {
  it("lets the commander place a symbol by clicking the map", async () => {
    const api = fakeApi({
      fieldDrawingMap: vi.fn(() => Promise.resolve(fieldMap())),
      addFieldDrawing: vi.fn(() => Promise.resolve({} as never)),
    });
    renderApp(<FieldMapPanel incidentId="inc-1" styleUrl={null} dir="rtl" />, { api, auth: fakeAuth(COMMANDER) });
    fireEvent.click(await screen.findByRole("radio", { name: /مركز القيادة المتقدّم/ }));
    fireEvent.click(await screen.findByRole("button", { name: "pick" }));
    fireEvent.change(screen.getByLabelText("نص"), { target: { value: "قرب البوابة" } });
    fireEvent.click(screen.getByRole("button", { name: "حفظ على الخريطة" }));
    await waitFor(() =>
      expect(api.addFieldDrawing).toHaveBeenCalledWith(
        "inc-1",
        expect.objectContaining({
          symbol: "command_post",
          geometry: { type: "Point", coordinates: [10.76, 34.74] },
          text: "قرب البوابة",
          count: null,
        }),
      ),
    );
  });

  it("shows a closed intervention's map frozen, read-only, and the hot-zone alert", async () => {
    const api = fakeApi({
      fieldDrawingMap: vi.fn(() =>
        Promise.resolve(
          fieldMap(
            {
              alerts: [
                {
                  assignment_id: "as-1",
                  resource_id: null,
                  label: "شاحنة 12",
                  zone_id: "d-1",
                  zone_text: null,
                  at: "2026-11-19T08:00:00Z",
                  location: { lat: 34.74, lon: 10.76 },
                  mine: false,
                },
              ],
            },
            { status: "closed", frozen: true, closed_at: "2026-11-19T09:00:00Z" },
          ),
        ),
      ),
    });
    renderApp(<FieldMapPanel incidentId="inc-1" styleUrl={null} dir="rtl" />, { api, auth: fakeAuth(COMMANDER) });
    expect(await screen.findByText("مجمّدة")).toBeInTheDocument();
    expect(screen.queryByRole("radio", { name: /مركز القيادة المتقدّم/ })).not.toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("شاحنة 12");
    expect(screen.getByRole("link", { name: "فتح نداء الحضور" })).toHaveAttribute("href", "/par?incident=inc-1");
    // The elements export in the three formats.
    expect(screen.getByRole("button", { name: /CSV/ })).toBeInTheDocument();
  });
});

describe("field measures", () => {
  it("measures distances, bearings and areas", () => {
    // One degree of latitude is about 111 km.
    expect(Math.round(distanceM([10, 34], [10, 35]) / 1000)).toBe(111);
    expect(compass(0)).toBe("N");
    expect(compass(100)).toBe("E");
    expect(compass(350)).toBe("N");
    expect(walkMinutes(500)).toBe(6);
    // A square of about 100 m by 100 m.
    const d = 100 / 111_195;
    const a = areaM2([
      [10, 34],
      [10 + d / Math.cos((34 * Math.PI) / 180), 34],
      [10 + d / Math.cos((34 * Math.PI) / 180), 34 + d],
      [10, 34 + d],
    ]);
    expect(Math.round(a / 100)).toBe(100);
  });

  it("builds a geometry only once there are enough clicks, and replays the history", () => {
    expect(geometryOf("area", [[0, 0], [1, 0]])).toBeNull();
    expect(geometryOf("area", [[0, 0], [1, 0], [1, 1]])).toEqual({ type: "Polygon", coordinates: [[[0, 0], [1, 0], [1, 1], [0, 0]]] });
    const g = { type: "Point" as const, coordinates: [0, 0] as [number, number] };
    const ev = (id: number, at: string, kind: "add" | "edit" | "delete") => ({
      id,
      drawing_id: "d",
      at,
      kind,
      symbol: "note",
      geometry: g,
      text: null,
      count: null,
      by_name: null,
    });
    const events = [ev(1, "2026-11-19T08:00:00Z", "add"), ev(2, "2026-11-19T09:00:00Z", "delete")];
    expect(replayAt(events, Date.parse("2026-11-19T08:30:00Z")).has("d")).toBe(true);
    expect(replayAt(events, Date.parse("2026-11-19T09:30:00Z")).has("d")).toBe(false);
  });
});
