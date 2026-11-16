// covers: OS15 (docs/phase-os15/design-os15.md): the building damage cards in the crisis axis and on the disasters map.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { buildingNo, buildingPoints, criterionLabel } from "../lib/buildings";
import { BUILDING_GRID, BUILDINGS_STATE, fakeCrisisApi } from "../test/crisisFixtures";
import { fakeApi, fakeAuth, renderApp } from "../test/render";
import { AxisPage } from "./AxisPage";
import { DisastersPage } from "./DisastersPage";

describe("building helpers", () => {
  it("numbers the placard and reads the grid in the reader's language", () => {
    expect(buildingNo(7)).toBe("B-007");
    expect(criterionLabel(BUILDING_GRID, "scour", "en")).toBe("Scour under the foundation");
    expect(criterionLabel(BUILDING_GRID, "scour", "ar")).toContain("تجويف");
    expect(criterionLabel(undefined, "x", "fr")).toBe("x");
    expect(buildingPoints("ax", BUILDINGS_STATE.buildings)[0]).toMatchObject({ axisId: "ax", number: 1, colour: "red" });
  });
});

describe("AxisPage buildings (OS15)", () => {
  it("shows the colours, the helpers and the file, and confirms the collapse warning", async () => {
    const api = fakeCrisisApi();
    renderApp(<AxisPage />, {
      api: fakeApi(api),
      auth: fakeAuth(claims(["ops_manager"], "21")),
      lang: "ar",
      path: "/axes/ax-nabeul?tab=buildings",
      route: "/axes/:id",
    });
    expect(await screen.findByText("≈ 12")).toBeInTheDocument();
    expect(screen.getByText(/عجز في الإيواء بحوالي 4/)).toBeInTheDocument();
    expect(screen.getByText(/قيّمت الفرق 4 مبنى/)).toBeInTheDocument();
    expect(screen.getByText("حي النور", { selector: "strong" })).toBeInTheDocument();
    expect(screen.getByText(/مبان حساسة غير خضراء/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "B-001" }));
    const file = await screen.findByRole("article");
    expect(within(file).getByText("تجويف تحت الأساس أو انجراف التربة حوله")).toBeInTheDocument();
    expect(within(file).getByText("الصورة لم تصل بعد")).toBeInTheDocument();
    fireEvent.click(within(file).getByRole("button", { name: "تأكيد تحذير «مبنى آيل للسقوط»" }));
    await waitFor(() => expect(api.buildingWarning).toHaveBeenCalledWith("ax-nabeul", 1));
  });

  it("lets the room set the neighbourhoods", async () => {
    const api = fakeCrisisApi();
    renderApp(<AxisPage />, {
      api: fakeApi(api),
      auth: fakeAuth(claims(["ops_manager"], "21")),
      lang: "en",
      path: "/axes/ax-nabeul?tab=buildings",
      route: "/axes/:id",
    });
    fireEvent.click(await screen.findByRole("button", { name: "Set the neighbourhoods" }));
    fireEvent.click(screen.getByRole("button", { name: "Add a neighbourhood" }));
    const names = screen.getAllByLabelText("Neighbourhood");
    const counts = screen.getAllByLabelText("Expected number of buildings");
    fireEvent.change(names[2] as HTMLElement, { target: { value: "Hay El Bahr" } });
    fireEvent.change(counts[2] as HTMLElement, { target: { value: "25" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() =>
      expect(api.buildingSectors).toHaveBeenCalledWith("ax-nabeul", [
        { name: "حي النور", estimated: 40 },
        { name: "حي الزيتون", estimated: 10 },
        { name: "Hay El Bahr", estimated: 25 },
      ]),
    );
  });

  it("hides the tab when the administrator withholds it", async () => {
    const api = fakeCrisisApi();
    renderApp(<AxisPage />, {
      api: fakeApi({ ...api, myFeatures: vi.fn(() => Promise.resolve({ granted: [], hidden: ["axes.buildings_view"], lent: {} })) }),
      auth: fakeAuth(claims(["ops_manager"], "21")),
      lang: "en",
      path: "/axes/ax-nabeul",
      route: "/axes/:id",
    });
    await screen.findAllByRole("tab");
    await waitFor(() => expect(screen.queryByRole("tab", { name: "Damaged buildings" })).not.toBeInTheDocument());
  });
});

describe("DisastersPage buildings (OS15)", () => {
  it("adds the colours of each open disaster to its card", async () => {
    const api = fakeCrisisApi();
    renderApp(<DisastersPage />, { api: fakeApi(api), auth: fakeAuth(claims(["ops_manager"], "21")), lang: "ar" });
    expect(await screen.findByText("1 أحمر")).toBeInTheDocument();
    expect(screen.getByText("2 أخضر")).toBeInTheDocument();
    expect(api.buildingsMap).toHaveBeenCalled();
  });
});

function claims(roles: string[], gouvernorat?: string) {
  return {
    sub: `u-${roles[0] ?? "x"}`,
    name: "Test",
    realm_access: { roles },
    ...(gouvernorat ? { gouvernorat_code: gouvernorat } : { scope_level: "national" }),
  };
}
