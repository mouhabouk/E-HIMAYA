// covers: «ء-حماية شريك» phase 2 (0172): a request between two bodies in the room's inbox: the room follows it (the
// asked body, its answer and their messages), may open a report from it, never declines it in that body's place.
import { screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { Inbound } from "../lib/liaison";
import { fakeApi, renderApp } from "../test/render";
import { Inbox } from "./LiaisonInbox";

const inbound = (extra: Partial<Inbound> = {}): Inbound => ({
  id: "in-1",
  body_id: "b-forest",
  body_name: "الغابات",
  channel: "app",
  kind: "support",
  category: null,
  title: "[SIM] جرافة لفتح مسلك",
  description: null,
  address: null,
  location: null,
  their_ref: null,
  received_at: "2026-12-06T20:00:00Z",
  state: "new",
  decided_at: null,
  decided_by_name: null,
  report_id: null,
  incident_id: null,
  decline_reason: null,
  simulated: false,
  nearby_incident_id: null,
  nearby_title: null,
  nearby_distance_m: null,
  ...extra,
});

describe("the room's inbox", () => {
  it("follows a request between two bodies without declining it", async () => {
    const api = fakeApi();
    vi.mocked(api.liaisonInbox).mockResolvedValue([
      inbound({
        to_body_id: "b-equip",
        to_body_name: "التجهيز",
        from_name: "عضو الغابات",
        answer_state: "en_route",
        answer_means: "جرافة",
        messages: [
          {
            id: "m1",
            direction: "in",
            text: "المسلك من الغرب",
            by_name: "عضو الغابات",
            at: "2026-12-06T20:01:00Z",
          },
        ],
      }),
      inbound({
        id: "in-2",
        title: "[SIM] غريق قرب الميناء",
        body_name: "الحرس",
      }),
    ]);
    renderApp(<Inbox />, { api });
    expect(await screen.findByText("التجهيز")).toBeInTheDocument();
    expect(screen.getByText("في الطريق")).toBeInTheDocument();
    expect(
      screen.getByText("عضو الغابات: المسلك من الغرب"),
    ).toBeInTheDocument();
    // One decline button: the request to the room; none on the request between two bodies.
    expect(screen.getAllByRole("button", { name: "رفض" })).toHaveLength(1);
  });
});
