// covers: the axes of the system on the permissions page (Yamen 2026-11-15/16, docs/phase-ax/design-ax.md): every
// axis with its state; stopping one for everyone shows what stops and sends a rule «hide» for everyone on «idea.<key>».
import { fireEvent, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { PermissionsPage } from "../pages/PermissionsPage";
import { fakeFeaturesApi } from "../test/featuresFixtures";
import { fakeApi, fakeAuth, renderApp } from "../test/render";

const ADMIN = { sub: "u-admin", name: "Test", realm_access: { roles: ["sysadmin"] }, scope_level: "national" };

describe("IdeasPanel", () => {
  it("lists the axes and stops one for everyone with a reason", async () => {
    const features = fakeFeaturesApi();
    renderApp(<PermissionsPage />, { api: fakeApi({ ...features }), auth: fakeAuth(ADMIN), path: "/permissions" });
    const panel = await screen.findByTestId("ideas-panel");
    const exposure = await within(panel).findByTestId("idea-exposure");
    expect(within(exposure).getByText("موقوف للجميع")).toBeInTheDocument();
    const liaison = within(panel).getByTestId("idea-liaison");
    expect(within(liaison).getByText("ظاهر")).toBeInTheDocument();
    expect(within(panel).getByText("الأساس الثابت (1)")).toBeInTheDocument();

    fireEvent.click(within(liaison).getByRole("button", { name: "حجب أو إيقاف" }));
    expect(within(liaison).getByText("يتوقف للجميع")).toBeInTheDocument();
    fireEvent.change(within(liaison).getByLabelText("السبب (يُكتب في سجل التدقيق)"), {
      target: { value: "[SIM] تجربة إيقاف المحور" },
    });
    fireEvent.click(within(liaison).getByRole("button", { name: "إيقاف المحور للجميع" }));
    await screen.findByText("طُبّق.");
    expect(features.createFeatureRule).toHaveBeenCalledWith(
      expect.objectContaining({ feature_key: "idea.liaison", effect: "hide", target_kind: "everyone", target: "*" }),
    );

    fireEvent.change(within(panel).getByRole("searchbox"), { target: { value: "OS14" } });
    expect(within(panel).queryByTestId("idea-liaison")).toBeNull();
    expect(within(panel).getByTestId("idea-exposure")).toBeInTheDocument();
  });
});
