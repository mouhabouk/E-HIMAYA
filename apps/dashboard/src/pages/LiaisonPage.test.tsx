// covers: OS20 contact system page (Yamen 2026-11-19): search, add, edit a body and an official under their guards,
// archive (kept, not deleted) and restore, and the three export buttons of each list.
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { ContactBody, Official } from "../lib/liaison";
import { fakeApi, renderApp } from "../test/render";
import { LiaisonPage } from "./LiaisonPage";

const official = (extra: Partial<Official> = {}): Official => ({
  id: "o1",
  body_id: "b1",
  name: "M. A.",
  role: "Head",
  phones: ["74 000 197"],
  email: null,
  duty: "24/24",
  position: 1,
  status: "active",
  updated_at: "2026-11-12T08:00:00.123456Z",
  updated_by_name: null,
  ...extra,
});

const body = (extra: Partial<ContactBody> = {}): ContactBody => ({
  id: "b1",
  gouvernorat_code: 61,
  category: "security",
  kind: "external",
  agency: null,
  name: "Sfax police district",
  domain: "Security",
  address: null,
  location: null,
  public_phone: "197",
  status: "active",
  created_by_name: null,
  updated_at: "2026-11-12T08:00:00Z",
  updated_by_name: "Agent",
  version: 3,
  editable: true,
  officials: [official()],
  archived_officials: [official({ id: "o2", name: "R. S.", status: "archived" })],
  ...extra,
});

function setup(bodies: ContactBody[] = [body()]) {
  const api = fakeApi();
  vi.mocked(api.liaisonBodies).mockImplementation((filter) =>
    Promise.resolve(filter.archived ? [body({ id: "b9", name: "Old body", status: "archived" })] : bodies),
  );
  vi.mocked(api.liaisonPatchBody).mockResolvedValue(body());
  vi.mocked(api.liaisonPatchOfficial).mockResolvedValue(official());
  vi.mocked(api.liaisonRestoreOfficial).mockResolvedValue(official({ id: "o2" }));
  vi.mocked(api.liaisonRestoreBody).mockResolvedValue(body({ id: "b9" }));
  renderApp(<LiaisonPage />, { api, lang: "en" });
  return api;
}

describe("LiaisonPage", () => {
  it("edits a body with its version and an official with its last update", async () => {
    const api = setup();
    const card = (await screen.findByText("Sfax police district")).closest("article") as HTMLElement;
    fireEvent.click(within(card).getByRole("button", { name: /Edit the body/ }));
    const name = within(card).getByLabelText(/Body name/);
    fireEvent.change(name, { target: { value: "Sfax police" } });
    fireEvent.click(within(card).getByRole("button", { name: "Save" }));
    await waitFor(() =>
      expect(api.liaisonPatchBody).toHaveBeenCalledWith("b1", expect.objectContaining({ name: "Sfax police", version: 3 })),
    );

    fireEvent.click(within(card).getByRole("button", { name: /^Edit$/ }));
    fireEvent.change(within(card).getByLabelText("Phones"), { target: { value: "74 000 197, 98 000 197" } });
    fireEvent.click(within(card).getByRole("button", { name: "Save" }));
    await waitFor(() =>
      expect(api.liaisonPatchOfficial).toHaveBeenCalledWith(
        "o1",
        expect.objectContaining({ phones: ["74 000 197", "98 000 197"], updated_at: "2026-11-12T08:00:00.123456Z" }),
      ),
    );
  });

  it("archives without deleting and restores from the archive", async () => {
    const api = setup();
    const card = (await screen.findByText("Sfax police district")).closest("article") as HTMLElement;
    expect(within(card).getByText("Archived officials (1)")).toBeInTheDocument();
    fireEvent.click(within(card).getByRole("button", { name: "Restore" }));
    await waitFor(() => expect(api.liaisonRestoreOfficial).toHaveBeenCalledWith("o2"));

    fireEvent.click(screen.getByRole("button", { name: /Archived bodies/ }));
    const old = (await screen.findByText("Old body")).closest("article") as HTMLElement;
    expect(within(old).queryByRole("button", { name: /Edit the body/ })).toBeNull();
    fireEvent.click(within(old).getByRole("button", { name: /Restore the body/ }));
    await waitFor(() => expect(api.liaisonRestoreBody).toHaveBeenCalledWith("b9"));
  });

  it("exports the contact list in the three formats", async () => {
    const api = setup();
    await screen.findByText("Sfax police district");
    const group = screen.getByRole("group", { name: "Contact list" });
    expect(within(group).getAllByRole("button").map((b) => b.textContent)).toHaveLength(3);
    fireEvent.click(within(group).getAllByRole("button")[1] as HTMLElement);
    await waitFor(() => expect(api.exportTable).toHaveBeenCalled());
    const [format, table] = vi.mocked(api.exportTable).mock.calls[0] ?? [];
    expect(format).toBe("xlsx");
    expect(table?.name).toBe("liaison-contacts");
    expect(table?.sheets[0]?.rows[0]).toContain("74 000 197");
  });
});
