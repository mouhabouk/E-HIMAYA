// covers: OS1 (docs/phase-os1/design-os1.md): the alerts also as CAP 1.2 XML, shown or hidden by the system
// administrator; the room reads the copies, the composer proposes the CAP values, nothing is sent.
import { fireEvent, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { capTone, checkCapSettings, type CapSettings, type CapSide } from "../lib/cap";
import { emptyForm, toMessageBody } from "../lib/messageForm";
import type { PlatformSetting } from "../lib/phase9Types";
import { SettingsPage } from "../pages/SettingsPage";
import { makeSettings } from "../test/phase9Fixtures";
import { fakeApi, fakeAuth, OPERATOR_CLAIMS, renderApp } from "../test/render";
import { MessageCapPanel } from "./CapPanels";

const SETTINGS: CapSettings = {
  public: false,
  approval_ref: null,
  approval_date: null,
  status: "Test",
  sender: "alerts@protectioncivile.tn",
  sender_name: { ar: "الحماية المدنية", fr: "Protection civile", en: "Civil Protection" },
  contact: "198",
  web: null,
  weather_authority: { ar: "المعهد الوطني للرصد الجوي", fr: "Institut national de la météorologie", en: "INM" },
  coastal: true,
  beach_radius_km: 1.5,
};

const XML = '<?xml version="1.0"?><alert xmlns="urn:oasis:names:tc:emergency:cap:1.2"><msgType>Alert</msgType></alert>';

const SIDE: CapSide = {
  enabled: true,
  public: false,
  exportable: true,
  proposed: { urgency: "Expected", certainty: "Likely", response: "Prepare" },
  items: [
    { identifier: "tn-pc-1", msg_type: "Alert", status: "Test", sent: "2026-11-15T10:00:00+01:00", expires: "2026-11-16T10:00:00+01:00", xml: XML },
  ],
};

function capSetting(value: CapSettings, editable = true): PlatformSetting {
  return { key: "alerts.cap", value, editable, version: 2, updated_by_name: null, updated_at: null };
}

function admin() {
  return fakeAuth({ ...OPERATOR_CLAIMS, realm_access: { roles: ["sysadmin"] }, scope_level: "national" });
}

describe("CAP settings check", () => {
  it("accepts the default and refuses a public feed without the Office's approval", () => {
    expect(checkCapSettings(SETTINGS)).toBeNull();
    expect(checkCapSettings({ ...SETTINGS, public: true })).toBe("approval");
    expect(checkCapSettings({ ...SETTINGS, public: true, approval_ref: "D-12", approval_date: "2026-11-10" })).toBeNull();
    expect(checkCapSettings({ ...SETTINGS, sender: "a b" })).toBe("sender");
    expect(checkCapSettings({ ...SETTINGS, web: "http://x.tn" })).toBe("web");
    expect(checkCapSettings({ ...SETTINGS, beach_radius_km: 20 })).toBe("radius");
  });

  it("tones a new alert, its update and its lifting", () => {
    expect(capTone("Alert")).toBe("tag--level-ok");
    expect(capTone("Update")).toBe("tag--level-warn");
    expect(capTone("Cancel")).toBe("tag--level-none");
  });
});

describe("CAP fields of an alert", () => {
  it("sends the chosen values and leaves the others to the server", () => {
    const form = {
      ...emptyForm("alert", new Date("2026-11-15T10:00:00Z")),
      titleAr: "رياح قوية",
      titleFr: "Vents forts",
      bodyAr: "نص",
      bodyFr: "texte",
      capUrgency: "Immediate",
      instruction: { ar: "ابقوا في المنازل", fr: "", en: "" },
    };
    const body = toMessageBody(form);
    expect(body.cap_urgency).toBe("Immediate");
    expect(body.cap_certainty).toBeNull();
    expect(body.cap_response).toBeNull();
    expect(body.instruction).toEqual({ ar: "ابقوا في المنازل", fr: "", en: "" });
  });
});

describe("CAP copy of a sent alert", () => {
  it("shows the versions and the XML on demand", async () => {
    const api = fakeApi({ messageCap: vi.fn(() => Promise.resolve(SIDE)) });
    renderApp(<MessageCapPanel messageId="m-1" enabled />, { api, lang: "fr" });
    expect(await screen.findByText("Copie CAP 1.2")).toBeTruthy();
    expect(screen.getByText("Flux fermé : clé partenaire seulement")).toBeTruthy();
    expect(screen.getByText("Se préparer")).toBeTruthy();
    expect(screen.queryByLabelText("Message CAP en XML")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Afficher le XML" }));
    expect(screen.getByLabelText("Message CAP en XML").textContent).toContain("<msgType>Alert</msgType>");
  });

  it("asks nothing while the export is hidden", () => {
    const messageCap = vi.fn(() => Promise.resolve(SIDE));
    renderApp(<MessageCapPanel messageId="m-1" enabled={false} />, { api: fakeApi({ messageCap }), lang: "fr" });
    expect(screen.queryByText("Copie CAP 1.2")).toBeNull();
    expect(messageCap).not.toHaveBeenCalled();
  });
});

describe("CAP in the national settings", () => {
  function setup(value: CapSettings) {
    const capPartners = vi.fn(() =>
      Promise.resolve([
        { id: "p1", name: "INM", key_last4: "a1b2", created_by: "Admin", created_at: "2026-11-15T09:00:00Z", revoked_at: null, last_read_at: null },
      ]),
    );
    const addCapPartner = vi.fn(() =>
      Promise.resolve({
        id: "p2",
        name: "ONPC",
        key: "cap_secret_key",
        key_last4: "_key",
        created_by: "Admin",
        created_at: "2026-11-15T09:10:00Z",
        revoked_at: null,
        last_read_at: null,
      }),
    );
    const api = fakeApi({
      platformSettings: vi.fn(() => Promise.resolve([...makeSettings(true), capSetting(value)])),
      capPartners,
      addCapPartner,
    });
    renderApp(<SettingsPage />, { api, auth: admin(), lang: "fr" });
    return { capPartners, addCapPartner };
  }

  it("lists the partners and shows a new key once", async () => {
    const { addCapPartner } = setup(SETTINGS);
    const card = await screen.findByTestId("cap-partners");
    const scope = within(card);
    expect(await scope.findByText("INM")).toBeTruthy();
    expect(scope.getByText("Jamais lu")).toBeTruthy();
    fireEvent.change(scope.getByLabelText("Partenaire"), { target: { value: "ONPC" } });
    fireEvent.click(scope.getByRole("button", { name: "Ajouter un partenaire" }));
    expect(await scope.findByText("cap_secret_key")).toBeTruthy();
    expect(addCapPartner).toHaveBeenCalledWith("ONPC");
  });

  it("prepares the partners' keys even while the axis of the export is stopped (2026-11-16)", async () => {
    const { capPartners } = setup(SETTINGS);
    expect(await screen.findByText("Export des alertes au format CAP 1.2")).toBeTruthy();
    expect(await screen.findByTestId("cap-partners")).toBeTruthy();
    expect(capPartners).toHaveBeenCalled();
  });
});
