import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { NABEUL_AXIS, SEAT, SEAT_UPDATE, fakeCrisisApi } from "../../test/crisisFixtures";
import { fakeApi, renderApp } from "../../test/render";
import { AxisSeats } from "./AxisSeats";

describe("AxisSeats", () => {
  it("lists the representations, switches the automatic attachment, records a phoned update and freezes", async () => {
    const crisis = fakeCrisisApi();
    renderApp(<AxisSeats axis={NABEUL_AXIS} />, { api: fakeApi(crisis), lang: "ar" });
    expect((await screen.findAllByText("الحرس البري", { exact: false })).length).toBeGreaterThan(0);
    expect(screen.getAllByText(SEAT.body_name).length).toBeGreaterThan(0);
    expect(await screen.findByText(`ما أُنجز: ${SEAT_UPDATE.done}`)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("switch"));
    await waitFor(() => expect(crisis.setAutoAttach).toHaveBeenCalledWith(NABEUL_AXIS.id, true, "info"));

    fireEvent.click(screen.getByRole("button", { name: "تدوين حيثيات بالهاتف" }));
    fireEvent.change(screen.getByLabelText("الحاجيات"), { target: { value: "زورقان" } });
    fireEvent.click(screen.getByRole("button", { name: "حفظ" }));
    await waitFor(() =>
      expect(crisis.recordSeatUpdate).toHaveBeenCalledWith(
        SEAT.id,
        expect.objectContaining({ needs: "زورقان", visibility: "shared", channel: "phone" }),
      ),
    );

    vi.spyOn(window, "prompt").mockReturnValue("انتهى دور الحرس");
    fireEvent.click(await screen.findByRole("button", { name: "تجميد" }));
    await waitFor(() => expect(crisis.freezeSeat).toHaveBeenCalledWith(SEAT.id, "انتهى دور الحرس"));
  });
});
