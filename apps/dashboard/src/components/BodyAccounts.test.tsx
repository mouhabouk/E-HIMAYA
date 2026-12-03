import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { fakeApi, fakeAuth, renderApp } from "../test/render";
import type { BodyAccount, ContactBody } from "../lib/liaison";
import { BodyAccountQueue, BodyAccounts } from "./BodyAccounts";

const ROW: BodyAccount = {
  id: "acc-1",
  body_id: "b-1",
  body_name: "الحرس الوطني",
  body_mode: "inside",
  full_name: "سامي الحرس",
  username: "sami.guard",
  email: null,
  phone: null,
  title: null,
  sub_unit: "الحرس البحري",
  status: "pending",
  reason: null,
  requested_by_name: "قاعة العمليات",
  requested_at: "2026-12-03T08:00:00Z",
  decided_by_name: null,
  decided_at: null,
  updated_at: "2026-12-03T08:00:00Z",
};

describe("BodyAccounts", () => {
  it("lets the room send the body's list to the administrator", async () => {
    const liaisonRequestBodyAccount = vi.fn(() => Promise.resolve(ROW));
    const api = fakeApi({ liaisonBodyAccounts: vi.fn(() => Promise.resolve([])), liaisonRequestBodyAccount });
    const body = { id: "b-1", status: "active", mode: "inside" } as ContactBody;
    renderApp(<BodyAccounts body={body} canWrite />, { api, lang: "ar" });
    fireEvent.click(screen.getByRole("button", { name: "حسابات الجهة" }));
    expect(await screen.findByText("لا حسابات لهذه الجهة.")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText(/الاسم واللقب/), { target: { value: "سامي الحرس" } });
    fireEvent.change(screen.getByLabelText(/اسم المستعمل/), { target: { value: "sami.guard" } });
    fireEvent.click(screen.getByRole("button", { name: "إرسال الطلب إلى مدير النظام" }));
    await waitFor(() =>
      expect(liaisonRequestBodyAccount).toHaveBeenCalledWith("b-1", expect.objectContaining({ username: "sami.guard" })),
    );
  });

  it("shows the administrator the temporary password once, after accepting", async () => {
    const liaisonApproveBodyAccount = vi.fn(() =>
      Promise.resolve({ account: { ...ROW, status: "active" as const }, temporary_password: "Ab3!xYz9Qw-1" }),
    );
    const api = fakeApi({ liaisonBodyAccountQueue: vi.fn(() => Promise.resolve([ROW])), liaisonApproveBodyAccount });
    const auth = fakeAuth({ sub: "admin", name: "مدير النظام", realm_access: { roles: ["sysadmin"] }, scope_level: "national" });
    renderApp(<BodyAccountQueue />, { api, auth, lang: "ar" });
    expect(await screen.findByText("sami.guard")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "قبول وتفعيل" }));
    expect(await screen.findByText("Ab3!xYz9Qw-1")).toBeInTheDocument();
    expect(liaisonApproveBodyAccount).toHaveBeenCalledWith("acc-1");
  });
});
