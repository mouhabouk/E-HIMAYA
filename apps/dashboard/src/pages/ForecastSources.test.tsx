import { screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { cellRing, type RiverDetail, type RiverPoint, type RiversOut } from "../lib/forecastSources";
import { fakeApi, fakeAuth, renderApp } from "../test/render";
import { ForecastSourcesPage } from "./ForecastSourcesPage";

const HEAD = { sub: "h-1", name: "Hela Head", realm_access: { roles: ["ops_manager"] }, gouvernorat_code: "32" };
const T = (fr: string) => ({ ar: fr, fr, en: fr });

function point(over: Partial<RiverPoint> = {}): RiverPoint {
  return {
    id: 1,
    key: "medjerda-bousalem",
    name: T("Bou Salem"),
    river: T("Medjerda"),
    lat: 36.61,
    lon: 8.97,
    gouvernorat_code: 32,
    enabled: true,
    thresholds: { "2": 310, "5": 520, "20": 860 },
    thresholds_source: "Open-Meteo Flood API (GloFAS reanalysis)",
    thresholds_years: 40,
    outlook: {
      level: "high",
      day: "2026-11-20",
      probability: 0.42,
      return_period: 20,
      issued_on: "2026-11-17",
      fetched_at: "2026-11-17T06:00:00Z",
      source: "[SIM] GloFAS",
      simulated: true,
    },
    medians: [120, 480, 905],
    ...over,
  };
}

function rivers(items: RiverPoint[]): RiversOut {
  return { items, attribution: "Copernicus", simulated: true, probability: 0.3, horizon_days: 10 };
}

function setup(path: string, detail?: RiverDetail) {
  const calm = point({ id: 2, key: "mellegue", name: T("Nebeur"), river: T("Mellègue"), outlook: null, medians: [] });
  const api = fakeApi({
    rivers: vi.fn(() => Promise.resolve(rivers([calm, point()]))),
    river: vi.fn(() => (detail ? Promise.resolve(detail) : Promise.reject(new Error("no")))),
  });
  return renderApp(<ForecastSourcesPage />, { api, auth: fakeAuth(HEAD), lang: "fr", path });
}

describe("ForecastSourcesPage (OS23)", () => {
  it("lists the river points, highest level first, with the [SIM] band and the Copernicus credit", async () => {
    setup("/weather/suggestions/rivers");
    const first = await screen.findByRole("link", { name: "Medjerda · Bou Salem" });
    const second = screen.getByRole("link", { name: "Mellègue · Nebeur" });
    expect(first.compareDocumentPosition(second) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.getAllByText("Élevé").length).toBeGreaterThan(0);
    expect(screen.getByText("42% > 20 ans")).toBeInTheDocument();
    expect(screen.getAllByText(/Copernicus/).length).toBeGreaterThan(0);
  });

  it("opens the window of one point with its hydrograph and its exceedance table", async () => {
    const detail: RiverDetail = {
      ...point(),
      members: 51,
      days: ["2026-11-18", "2026-11-19", "2026-11-20"].map((day, i) => ({
        day,
        min: 50,
        p25: 90 + i * 100,
        median: 120 + i * 390,
        p75: 200 + i * 400,
        max: 300 + i * 500,
        exceed: { "2": 0.1 * i, "5": 0.2 * i, "20": i === 2 ? 0.42 : 0 },
      })),
    };
    setup("/weather/suggestions/rivers?point=1", detail);
    expect(await screen.findByRole("heading", { name: "Medjerda · Bou Salem" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: /./ })).toBeInTheDocument();
    expect(screen.getByText("42%")).toBeInTheDocument();
  });
});

describe("cellRing", () => {
  it("closes the square of a grid cell around its point", () => {
    const ring = cellRing(36, 9, 0.5);
    expect(ring).toHaveLength(5);
    expect(ring[0]).toEqual([8.75, 35.75]);
    expect(ring[2]).toEqual([9.25, 36.25]);
    expect(ring[4]).toEqual(ring[0]);
  });
});
