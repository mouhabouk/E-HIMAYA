import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { NABEUL_AXIS, SHARE, fakeCrisisApi } from "../../test/crisisFixtures";
import { fakeApi, renderApp } from "../../test/render";
import { AxisMemoryShares } from "./AxisMemoryShares";

describe("AxisMemoryShares", () => {
  it("lists the closed crises inside an open crisis, the same kind first", async () => {
    const crisis = fakeCrisisApi();
    const past = {
      ...NABEUL_AXIS,
      id: "old",
      number: "AX-OLD",
      name: "فيضانات 2018",
      status: "closed" as const,
      closure: "final" as const,
    };
    vi.mocked(crisis.crisisAxes).mockResolvedValue([past]);
    renderApp(<AxisMemoryShares axis={NABEUL_AXIS} />, {
      api: fakeApi(crisis),
      lang: "ar",
    });
    const link = await screen.findByRole("link", { name: /فيضانات 2018/ });
    expect(link).toHaveAttribute("href", "/axes/old");
    expect(crisis.axisShares).not.toHaveBeenCalled();
  });

  it("opens the closed axis to all the bodies and withdraws an opening with its reason", async () => {
    const crisis = fakeCrisisApi();
    const axis = { ...NABEUL_AXIS, status: "closed" as const, can_share: true };
    renderApp(<AxisMemoryShares axis={axis} />, {
      api: fakeApi(crisis),
      lang: "ar",
    });
    expect(await screen.findByText(SHARE.request)).toBeInTheDocument();
    expect(
      screen.getByRole("group", { name: "فتح المحور للجهات" }),
    ).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("الطلب (من طلب، متى، وبأي وسيلة)"), {
      target: { value: "قرار القائد" },
    });
    fireEvent.click(screen.getByRole("button", { name: "فتح المحور" }));
    await waitFor(() =>
      expect(crisis.shareAxis).toHaveBeenCalledWith(axis.id, {
        body_id: null,
        request: "قرار القائد",
      }),
    );

    vi.spyOn(window, "prompt").mockReturnValue("انتهى الغرض");
    fireEvent.click(screen.getByRole("button", { name: "سحب الفتح" }));
    await waitFor(() =>
      expect(crisis.withdrawAxisShare).toHaveBeenCalledWith(
        axis.id,
        SHARE.id,
        "انتهى الغرض",
      ),
    );
  });

  it("shows no buttons to a reader who is not the commander", async () => {
    renderApp(
      <AxisMemoryShares axis={{ ...NABEUL_AXIS, status: "closed" }} />,
      { api: fakeApi(fakeCrisisApi()), lang: "ar" },
    );
    await screen.findByText(SHARE.request);
    expect(screen.queryByRole("button", { name: "فتح المحور" })).toBeNull();
    expect(screen.queryByRole("button", { name: "سحب الفتح" })).toBeNull();
  });
});
