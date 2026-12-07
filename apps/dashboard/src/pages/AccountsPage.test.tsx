// covers: قاعدة الأزرار (Yamen 2026-11-19): the accounts page shows its add, update and delete (disable) buttons, each
// held by its own catalogue key so the system administrator reveals or withholds it (data-feature).
import { screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ACCOUNT_ADMIN_CLAIMS, makeAccount } from "../test/phase9Fixtures";
import { fakeApi, fakeAuth, renderApp } from "../test/render";
import { AccountsPage } from "./AccountsPage";

describe("AccountsPage buttons", () => {
  it("gives each of the page's buttons its own key", async () => {
    const api = fakeApi({
      accounts: vi.fn(() => Promise.resolve({ items: [makeAccount()], next_cursor: null })),
    });
    renderApp(<AccountsPage />, { api, auth: fakeAuth(ACCOUNT_ADMIN_CLAIMS), lang: "ar" });
    await screen.findByText("sami.op");
    const keys = [...document.querySelectorAll("[data-feature]")].map((e) => e.getAttribute("data-feature"));
    expect(keys).toEqual(expect.arrayContaining(["accounts.search", "accounts.add", "accounts.edit", "accounts.delete"]));
    const disable = document.querySelector('[data-feature="accounts.delete"]');
    expect(disable).toHaveClass("btn--danger");
  });
});

// covers: the second factor by SMS (Yamen 2026-12-07): the account's mobile number is shown and changed from the page.
describe("AccountsPage mobile number", () => {
  it("writes the number as the API wants it, and refuses a wrong one", async () => {
    const { fireEvent, waitFor } = await import("@testing-library/react");
    const updateAccount = vi.fn(() => Promise.resolve(makeAccount()));
    const api = fakeApi({
      accounts: vi.fn(() => Promise.resolve({ items: [makeAccount()], next_cursor: null })),
      updateAccount,
    });
    renderApp(<AccountsPage />, { api, auth: fakeAuth(ACCOUNT_ADMIN_CLAIMS), lang: "en" });
    await screen.findByText("sami.op");
    fireEvent.click(screen.getByRole("button", { name: "Edit roles and mobile" }));
    const field = screen.getByLabelText("Mobile (SMS code)");
    fireEvent.change(field, { target: { value: "12 345 678" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(updateAccount).not.toHaveBeenCalled();
    fireEvent.change(field, { target: { value: "22 333 444" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(updateAccount).toHaveBeenCalled());
    expect((updateAccount.mock.calls[0] as unknown[])[1]).toMatchObject({ phone_number: "+21622333444" });
  });
});
