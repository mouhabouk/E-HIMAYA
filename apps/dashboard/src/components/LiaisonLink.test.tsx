// covers: OS20-1 (design-os20-1.md): the share of a report with a body's system (what is sent, the reason for personal
// data), its stages, the red call bar without a receipt, a closed report read-only, and the phone fallback.
import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { IncidentLiaison, Party, Share } from "../lib/liaison";
import { makeIncidentDetail } from "../test/fixtures";
import { fakeApi, renderApp } from "../test/render";
import { LiaisonPanel } from "./LiaisonPanel";

const LEVEL = {
  level: 2 as const,
  note: null,
  set_by_name: "عون",
  set_at: "2026-11-19T08:00:00Z",
};

const party = (extra: Partial<Party> = {}): Party => ({
  id: "p1",
  body_id: "b-gn",
  official_id: null,
  body_name: "الحرس الوطني بصفاقس",
  official_name: "رئيس المنطقة",
  official_role: null,
  phones: ["74 000 193"],
  public_phone: "193",
  agency: "national_guard",
  category: "security",
  suggested: false,
  reason: null,
  added_by_name: "عون",
  added_at: "2026-11-19T08:00:00Z",
  removed_at: null,
  last_result: null,
  calls: [],
  channel: "two_way",
  share: null,
  ...extra,
});

const share = (extra: Partial<Share> = {}): Share => ({
  id: "s1",
  channel: "two_way",
  fields: ["kind", "location", "time"],
  reason: null,
  note: null,
  state: "accepted",
  sent_at: "2026-11-19T08:01:00Z",
  received_at: "2026-11-19T08:01:02Z",
  accepted_at: "2026-11-19T08:02:00Z",
  means: "دورية 12",
  eta_at: "2026-11-19T08:14:00Z",
  en_route_at: null,
  on_scene_at: null,
  declined_at: null,
  declined_reason: null,
  attempts: 1,
  call_now: false,
  simulated: false,
  by_name: "عون صفاقس",
  messages: [],
  ...extra,
});

function setup(p: Party, status: string = "open") {
  const incident = { ...makeIncidentDetail(), status } as ReturnType<
    typeof makeIncidentDetail
  >;
  const view: IncidentLiaison = {
    incident_id: incident.id,
    gouvernorat_code: 61,
    level: LEVEL,
    parties: [p],
    suggestions: [],
  };
  const api = fakeApi({
    liaisonIncident: vi.fn(() => Promise.resolve(view)),
    liaisonShareOffer: vi.fn(() =>
      Promise.resolve({
        channel: "two_way" as const,
        profile: {
          kind: "send" as const,
          location: "send" as const,
          time: "send" as const,
          casualties: "send" as const,
          photos: "reason" as const,
          reporter: "never" as const,
        },
        preview: { kind: "fire" },
      }),
    ),
    liaisonShare: vi.fn(() => Promise.resolve(share({ state: "received" }))),
    liaisonMessage: vi.fn(() => Promise.resolve(share())),
    liaisonHandOver: vi.fn(() =>
      Promise.resolve(
        share({
          purpose: "handover",
          handover_what: "fire",
          handed_at: "2026-11-19T08:20:00Z",
        }),
      ),
    ),
  });
  return {
    ...renderApp(<LiaisonPanel incident={incident} />, { api }),
    incident,
  };
}

describe("PartyLink", () => {
  it("shares what the agreement allows, personal data only with a reason", async () => {
    const { api, incident } = setup(party());
    fireEvent.click(
      await screen.findByRole("button", {
        name: /مشاركة آلية مع منظومة الجهة/,
      }),
    );
    const reporter = await screen.findByRole("checkbox", {
      name: /هوية المُبلِّغ/,
    });
    expect(reporter).toBeDisabled();
    expect(screen.getByRole("checkbox", { name: /نوع الحادث/ })).toBeDisabled();
    fireEvent.click(screen.getByRole("checkbox", { name: /الصور/ }));
    const send = screen.getByRole("button", { name: /^إرسال$/ });
    expect(send).toBeDisabled();
    fireEvent.change(screen.getByLabelText(/سبب مشاركة المعطيات الشخصية/), {
      target: { value: "تحديد مكان الحريق" },
    });
    fireEvent.click(send);
    await waitFor(() =>
      expect(api.liaisonShare).toHaveBeenCalledWith(incident.id, "p1", {
        fields: ["kind", "location", "time", "casualties", "photos"],
        reason: "تحديد مكان الحريق",
        note: null,
      }),
    );
  });

  it("follows the stages and writes a short message", async () => {
    const { api, incident } = setup(party({ share: share() }));
    const track = await screen.findByRole("list", { name: /مراحل المشاركة/ });
    expect(track).toHaveTextContent("قُبل");
    expect(screen.getByText("دورية 12")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    fireEvent.change(screen.getByPlaceholderText("رسالة قصيرة للجهة"), {
      target: { value: "الطريق مغلق شمالا" },
    });
    fireEvent.click(screen.getByRole("button", { name: "إرسال الرسالة" }));
    await waitFor(() =>
      expect(api.liaisonMessage).toHaveBeenCalledWith(
        incident.id,
        "p1",
        "الطريق مغلق شمالا",
      ),
    );
  });

  it("hands the report over to the body, once", async () => {
    const { api, incident } = setup(party({ share: share() }));
    fireEvent.change(await screen.findByLabelText("ما يُسلَّم"), {
      target: { value: "fire" },
    });
    fireEvent.click(
      screen.getByRole("button", { name: "سلّم المهمة إلى الحرس الوطني بصفاقس" }),
    );
    await waitFor(() =>
      expect(api.liaisonHandOver).toHaveBeenCalledWith(incident.id, "p1", "fire"),
    );
  });

  it("shows a handed-over report without the hand-over button", async () => {
    setup(
      party({
        share: share({ purpose: "handover", handover_what: "injured" }),
      }),
    );
    expect(await screen.findByText("تسليم المصاب")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /سلّم المهمة إلى/ }),
    ).not.toBeInTheDocument();
  });

  it("raises the red bar without a receipt and opens the call", async () => {
    setup(
      party({
        share: share({
          state: "pending",
          received_at: null,
          accepted_at: null,
          means: null,
          eta_at: null,
          attempts: 3,
          call_now: true,
        }),
      }),
    );
    const bar = await screen.findByRole("alert");
    expect(bar).toHaveTextContent(/اتصل بهم الآن/);
    fireEvent.click(screen.getByRole("button", { name: /اتصل الآن/ }));
    expect(await screen.findByRole("dialog")).toBeInTheDocument();
  });

  it("is read-only on a closed report", async () => {
    setup(party({ share: share() }), "closed");
    expect(
      await screen.findByText("البلاغ مغلق: للاطلاع فقط"),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "إرسال الرسالة" }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /إرسال تحديث البيانات/ }),
    ).not.toBeInTheDocument();
  });

  it("shows nothing more for a body reached by phone", async () => {
    setup(party({ channel: "phone" }));
    expect(await screen.findByText("الحرس الوطني بصفاقس")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /مشاركة آلية/ }),
    ).not.toBeInTheDocument();
  });
});
