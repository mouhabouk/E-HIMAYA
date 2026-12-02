// covers: crisis management, first step (Yamen 2026-12-02): the national crisis of an intervention and the
// instructions the room writes down, with their buttons and the export.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { CrisisCommand, Instruction } from "../lib/crisisCommand";
import type { IncidentDetail } from "../lib/types";
import { fakeApi, renderApp } from "../test/render";
import { CrisisCommandPanel } from "./CrisisCommandPanel";

const incident = { id: "inc-1", status: "open" } as unknown as IncidentDetail;

const row: Instruction = {
  id: "ins-1",
  incident_id: "inc-1",
  gouvernorat_code: 61,
  source_kind: "regional_committee",
  source_name: "اللجنة الجهوية بصفاقس",
  given_by: "الكاتب العام للولاية",
  channel: "phone",
  received_at: "2026-12-02T18:00:00Z",
  body: "إخلاء الحي المحاذي للوادي",
  read_back: true,
  state: "active",
  archive_reason: null,
  recorded_by: "عون القاعة",
  created_at: "2026-12-02T18:01:00Z",
  updated_by: null,
  updated_at: "2026-12-02T18:01:00Z",
};

const idle: CrisisCommand = {
  active: null,
  history: [],
  committee_gate: true,
  can_activate: false,
};

describe("CrisisCommandPanel", () => {
  it("lists the incoming instructions with their buttons and the three exports", async () => {
    const api = fakeApi({
      nationalCrisis: vi.fn(() => Promise.resolve(idle)),
      incomingInstructions: vi.fn(() => Promise.resolve([row])),
    });
    renderApp(<CrisisCommandPanel incident={incident} canWrite />, {
      api,
      lang: "ar",
    });
    const panel = await screen.findByRole("region", {
      name: "إدارة الأزمة والتعليمات الواردة",
    });
    expect(
      await within(panel).findByText("إخلاء الحي المحاذي للوادي"),
    ).toBeInTheDocument();
    expect(within(panel).getByText("أُعيدت قراءتها")).toBeInTheDocument();
    expect(
      within(panel).getByRole("button", { name: "تدوين تعليمة واردة" }),
    ).toHaveAttribute("data-feature", "incidents.instructions_add");
    expect(
      within(panel).getByRole("button", { name: "تعديل" }),
    ).toHaveAttribute("data-feature", "incidents.instructions_edit");
    expect(
      within(panel).getByRole("button", { name: "أرشفة" }),
    ).toHaveAttribute("data-feature", "incidents.instructions_archive");
    // No activation button for an account that is not the head of the central room.
    expect(
      within(panel).queryByRole("button", { name: "تفعيل إدارة الأزمة" }),
    ).toBeNull();
    for (const name of ["CSV", "Excel", "PDF"])
      expect(
        within(panel).getByRole("button", { name: new RegExp(name) }),
      ).toBeInTheDocument();
  });

  it("lets the head of the central room activate, with the reference of the instructions", async () => {
    let activated = false;
    const active = {
      ...idle,
      can_activate: true,
      active: {
        id: "a-1",
        incident_id: "inc-1",
        reference: "برقية 12",
        reference_date: "2026-12-02",
        note: null,
        state: "active" as const,
        activated_by: "رئيس القاعة",
        activated_at: "2026-12-02T19:00:00Z",
        ended_by: null,
        ended_at: null,
        end_reason: null,
      },
    };
    const activateNationalCrisis = vi.fn(() => {
      activated = true;
      return Promise.resolve(active);
    });
    const api = fakeApi({
      nationalCrisis: vi.fn(() =>
        Promise.resolve(activated ? active : { ...idle, can_activate: true }),
      ),
      activateNationalCrisis,
    });
    renderApp(<CrisisCommandPanel incident={incident} canWrite />, {
      api,
      lang: "ar",
    });
    fireEvent.click(
      await screen.findByRole("button", { name: "تفعيل إدارة الأزمة" }),
    );
    fireEvent.change(screen.getByLabelText(/مرجع التعليمات القيادية/), {
      target: { value: "برقية 12" },
    });
    fireEvent.click(
      screen.getByRole("button", {
        name: /تفعيل: يصبح هذا التدخّل أزمة وطنية/,
      }),
    );
    await waitFor(() => expect(activateNationalCrisis).toHaveBeenCalled());
    expect(activateNationalCrisis).toHaveBeenCalledWith(
      "inc-1",
      expect.objectContaining({ reference: "برقية 12" }),
    );
    expect(await screen.findByText(/برقية 12/)).toBeInTheDocument();
  });
});
