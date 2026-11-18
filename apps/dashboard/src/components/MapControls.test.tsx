// covers: additions/36-map-controls (Yamen 2026-11-17): + and − on every map, the return to the view of the page, and
// the background chip: available online, disabled with its reason offline, gone when the administrator hides
// «map.satellite»; the choice switches the map to the satellite imagery under the page's own layers.
import { act, fireEvent, screen, waitFor } from "@testing-library/react";
import type { Map as MlMap } from "maplibre-gl";
import { afterEach, describe, expect, it, vi } from "vitest";
import { BASEMAP, fakeBasemapApi } from "../test/basemapFixtures";
import { NO_FEATURES } from "../test/featuresData";
import { fakeApi, renderApp } from "../test/render";
import { MapControls } from "./MapControls";

/** A MapLibre map reduced to what the control uses: a style with one street layer and one layer of the page. */
function fakeMap() {
  const container = document.createElement("div");
  document.body.appendChild(container);
  const sources = new Map<string, { type: string; tiles?: string[] }>([
    ["osm", { type: "raster" }],
    ["reports", { type: "geojson" }],
  ]);
  const layers: { id: string; type: string; source?: string; layout?: Record<string, string> }[] = [
    { id: "osm", type: "raster", source: "osm" },
    { id: "reports", type: "circle", source: "reports" },
  ];
  let zoom = 8;
  const map = {
    getContainer: () => container,
    getZoom: () => zoom,
    easeTo: vi.fn((o: { zoom: number }) => {
      zoom = o.zoom;
    }),
    on: vi.fn(),
    off: vi.fn(),
    once: vi.fn(),
    getStyle: () => ({ layers }),
    getSource: (id: string) => sources.get(id),
    getLayer: (id: string) => layers.find((l) => l.id === id),
    addSource: (id: string, spec: { type: string; tiles: string[] }) => sources.set(id, spec),
    removeSource: (id: string) => sources.delete(id),
    addLayer: (layer: { id: string; type: string; source: string }, before?: string) => {
      const at = before ? layers.findIndex((l) => l.id === before) : layers.length;
      layers.splice(at, 0, layer);
    },
    removeLayer: (id: string) => layers.splice(layers.findIndex((l) => l.id === id), 1),
    setLayoutProperty: (id: string, _k: string, v: string) => {
      const l = layers.find((x) => x.id === id);
      if (l) l.layout = { visibility: v };
    },
  };
  return { map: map as unknown as MlMap, easeTo: map.easeTo, layers, container };
}

/** The browser's network flag (mocks are restored after each test). */
const online = { mockReturnValue: (v: boolean) => vi.spyOn(navigator, "onLine", "get").mockReturnValue(v) };

afterEach(() => {
  localStorage.clear();
});

describe("MapControls", () => {
  it("zooms, returns to the view and switches to the satellite under the page's layers", async () => {
    online.mockReturnValue(true);
    const { map, easeTo, layers } = fakeMap();
    const home = vi.fn();
    renderApp(<MapControls map={map} onHome={home} />, { api: fakeApi(fakeBasemapApi()), lang: "ar" });
    fireEvent.click(screen.getByRole("button", { name: "تكبير" }));
    expect(easeTo).toHaveBeenLastCalledWith(expect.objectContaining({ zoom: 9 }));
    fireEvent.click(screen.getByRole("button", { name: "تصغير" }));
    expect(easeTo).toHaveBeenLastCalledWith(expect.objectContaining({ zoom: 8 }));
    fireEvent.click(screen.getByRole("button", { name: "العودة إلى منطقة العرض" }));
    expect(home).toHaveBeenCalled();

    const chip = await screen.findByRole("button", { name: "ساتيليت" });
    await waitFor(() => expect(chip).toHaveAttribute("aria-disabled", "false"));
    fireEvent.click(chip);
    await waitFor(() => expect(layers.map((l) => l.id)).toEqual(["osm", "ehimaya-basemap", "reports"]));
    expect(layers[0]?.layout).toEqual({ visibility: "none" });
    // The page's layers (and their cards) stay drawn over the imagery, whatever the background (Yamen 2026-11-17).
    expect(layers.find((l) => l.id === "reports")?.layout).toBeUndefined();
    expect(screen.getByRole("button", { name: "خريطة" })).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(screen.getByLabelText("أسماء الأماكن"));
    await waitFor(() => expect(layers.map((l) => l.id)).toContain("ehimaya-basemap-labels"));
    fireEvent.click(screen.getByRole("button", { name: "خريطة" }));
    await waitFor(() => expect(layers[0]?.layout).toEqual({ visibility: "visible" }));
    expect(layers.find((l) => l.id === "reports")?.layout).toBeUndefined();
  });

  it("keeps the street map without internet and says why", async () => {
    online.mockReturnValue(false);
    const { map } = fakeMap();
    const b = fakeBasemapApi();
    renderApp(<MapControls map={map} />, { api: fakeApi(b), lang: "ar" });
    const chip = screen.getByRole("button", { name: "ساتيليت" });
    expect(chip).toHaveAttribute("aria-disabled", "true");
    expect(chip).toHaveAccessibleDescription("صور الساتيليت تحتاج اتصالا بالإنترنت");
    fireEvent.click(chip);
    expect(b.basemap).not.toHaveBeenCalled();
    // Back online: the imagery is offered again.
    online.mockReturnValue(true);
    act(() => {
      window.dispatchEvent(new Event("online"));
    });
    await waitFor(() => expect(screen.getByRole("button", { name: "ساتيليت" })).toHaveAttribute("aria-disabled", "false"));
  });

  it("has no background chip when the administrator hides the satellite", async () => {
    online.mockReturnValue(true);
    const { map } = fakeMap();
    const b = fakeBasemapApi();
    const api = fakeApi({ ...b, myFeatures: vi.fn(() => Promise.resolve({ ...NO_FEATURES, hidden: ["map.satellite"] })) });
    renderApp(<MapControls map={map} />, { api, lang: "ar" });
    await waitFor(() => expect(api.myFeatures).toHaveBeenCalled());
    await waitFor(() => expect(screen.queryByRole("button", { name: "ساتيليت" })).not.toBeInTheDocument());
    expect(screen.getByRole("button", { name: "تكبير" })).toBeInTheDocument();
  });

  it("takes the imagery from its caller on a screen without a staff sign-in", async () => {
    online.mockReturnValue(true);
    const { map, layers } = fakeMap();
    const b = fakeBasemapApi();
    renderApp(<MapControls map={map} basemap={BASEMAP} satellite size="tv" />, { api: fakeApi(b), lang: "ar" });
    fireEvent.click(screen.getByRole("button", { name: "ساتيليت" }));
    await waitFor(() => expect(layers.map((l) => l.id)).toContain("ehimaya-basemap"));
    expect(b.basemap).not.toHaveBeenCalled();
  });
});
