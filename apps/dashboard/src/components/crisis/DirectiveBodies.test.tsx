import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { DIRECTIVES, fakeCrisisApi, first } from "../../test/crisisFixtures";
import { fakeApi, renderApp } from "../../test/render";
import type { Directive } from "../../lib/crisis";
import { DirectiveTargets } from "./DirectiveBodies";

const listed: Directive = {
  ...first(DIRECTIVES),
  issuer_role: "committee",
  bodies_audience: "listed",
  can_record_bodies: true,
  targets: [
    {
      body_id: "b-guard",
      body_name: "الحرس الوطني",
      body_mode: "contacted",
      sub_unit: "الحرس البحري",
      listed: true,
      status: "issued",
      status_reason: null,
      channel: null,
      updated_by_name: null,
      updated_at: "2026-12-02T20:00:00Z",
    },
  ],
};

describe("DirectiveTargets", () => {
  it("shows each body with its sub-unit and lets the room record its receipt after the call", async () => {
    const directiveBodyStatus = vi.fn(() => Promise.resolve(listed));
    const api = fakeApi({ ...fakeCrisisApi(), directiveBodyStatus });
    renderApp(<DirectiveTargets d={listed} />, { api, lang: "ar" });
    expect(screen.getByText("خاصة بجهات محددة")).toBeInTheDocument();
    expect(screen.getAllByText("الحرس الوطني").length).toBeGreaterThan(0);
    expect(screen.getByText(/الحرس البحري/)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("الجهة"), {
      target: { value: "b-guard" },
    });
    fireEvent.click(screen.getByRole("button", { name: "تسجيل استلام الجهة" }));
    await waitFor(() =>
      expect(directiveBodyStatus).toHaveBeenCalledWith(
        listed.id,
        "b-guard",
        "received",
        "",
      ),
    );
  });

  it("shows nothing for a directive to the rooms only", () => {
    const { container } = renderApp(
      <DirectiveTargets d={first(DIRECTIVES)} />,
      { api: fakeApi(fakeCrisisApi()) },
    );
    expect(container.querySelector(".directive__bodies")).toBeNull();
  });
});
