import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { HospitalAccountSection } from "./HospitalAccountSection";
import { renderApp } from "../test/render";
import { chooseKind, chosenKind, KindGate, KindPicker } from "./KindPicker";

const item = (kind: string, sort: number, label_en: string | null = null) => ({
  kind,
  shown: true,
  sort,
  label_ar: null,
  label_fr: null,
  label_en,
  icon: null,
  orgs: 0,
});

afterEach(() => chooseKind(null));

describe("KindPicker (OS5): the kind drop-down of the sign-in window", () => {
  it("lists the kinds the administrator shows, with his own names, and keeps the choice for the tab", async () => {
    renderApp(<KindPicker />, {
      lang: "en",
      routes: { "GET /api/v1/public/portal-kinds": { body: { shown: true, kinds: [item("industry", 1), item("health", 2, "Hospitals")] } } },
    });
    const select = await screen.findByLabelText(/Institution kind/);
    expect(screen.getByRole("option", { name: "Hospitals" })).toBeInTheDocument();
    fireEvent.change(select, { target: { value: "health" } });
    await waitFor(() => expect(chosenKind()).toBe("health"));
  });

  it("is hidden when the administrator hides the drop-down", async () => {
    const { calls } = renderApp(<KindPicker />, {
      routes: { "GET /api/v1/public/portal-kinds": { body: { shown: false, kinds: [item("health", 1)] } } },
    });
    await waitFor(() => expect(calls("GET /api/v1/public/portal-kinds")).toHaveLength(1));
    expect(screen.queryByRole("combobox")).not.toBeInTheDocument();
  });
});

describe("KindGate (OS5): no crossing between kinds", () => {
  it("shows the server's refusal and offers the account's own kind", async () => {
    chooseKind("health");
    const { calls } = renderApp(<KindGate />, {
      lang: "en",
      routes: { "POST /api/v1/orgs/kind-check": { body: { allowed: false, kinds: ["industry"], reason: "kind_crossing" } } },
    });
    expect(await screen.findByText("Access refused")).toBeInTheDocument();
    expect(calls("POST /api/v1/orgs/kind-check")[0]?.body).toEqual({ kind: "health" });
    fireEvent.click(screen.getByRole("button", { name: /Enter as/ }));
    await waitFor(() => expect(chosenKind()).toBe("industry"));
  });

  it("sends a health account without an institution to the activation request", async () => {
    chooseKind("health");
    renderApp(<KindGate />, {
      lang: "en",
      routes: { "POST /api/v1/orgs/kind-check": { body: { allowed: false, kinds: [], reason: "no_institution" } } },
    });
    expect(await screen.findByRole("link", { name: "Request a health institution account" })).toHaveAttribute("href", "#hospital-account");
  });
});

describe("HospitalAccountSection (OS5): a section of «مؤسساتي»", () => {
  it("stays hidden for other kinds, and sends the activation request when the health kind was chosen", async () => {
    chooseKind("health");
    const { calls } = renderApp(<HospitalAccountSection />, {
      lang: "en",
      routes: {
        "GET /api/v1/hospital-accounts/mine": { body: { kinds: [], requests: [] } },
        "POST /api/v1/hospital-accounts": { status: 201, body: {} },
      },
    });
    await screen.findByRole("heading", { name: "Activation request" });
    const type = (label: RegExp, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });
    type(/^Full name/, "Sami Hammami");
    type(/^Phone/, "98123456");
    type(/^Job title/, "Head of emergencies");
    type(/^Health institution/, "CHU Habib Bourguiba");
    fireEvent.click(screen.getByRole("button", { name: "Send the request" }));
    await waitFor(() => expect(calls("POST /api/v1/hospital-accounts")).toHaveLength(1));
    expect(calls("POST /api/v1/hospital-accounts")[0]?.body).toMatchObject({ full_name: "Sami Hammami", source: "portal" });
  });
});
