import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { fakeApi, renderApp } from "../test/render";
import { oneSheet } from "../lib/exports";
import { ExportButtons } from "./ExportButtons";

// The export rule (Yamen 2026-11-18): the same three buttons, CSV, Excel and PDF, in this order, under every table.
describe("ExportButtons", () => {
  Object.assign(URL, { createObjectURL: vi.fn(() => "blob:file"), revokeObjectURL: vi.fn() });

  it("offers CSV, Excel and PDF and asks the export route for the format pressed", async () => {
    const file = vi.fn(() => Promise.resolve({ blob: new Blob(["x"]), filename: "a.xlsx" }));
    renderApp(<ExportButtons label="الجرد" file={file} />, { lang: "ar" });
    const group = screen.getByRole("group", { name: "الجرد" });
    const names = [...group.querySelectorAll("button")].map((b) => b.textContent);
    expect(names).toEqual(["CSV", "Excel", "PDF"]);
    fireEvent.click(screen.getByRole("button", { name: "Excel" }));
    await waitFor(() => expect(file).toHaveBeenCalledWith("xlsx"));
  });

  it("sends the table a screen computed to the shared export", async () => {
    const exportTable = vi.fn(() => Promise.resolve({ blob: new Blob(["%PDF"]), filename: "t.pdf" }));
    const table = oneSheet("inspections-places", "حالة الأماكن", ["المكان"], [["مركز أريانة"]]);
    renderApp(<ExportButtons table={() => table} />, { api: fakeApi({ exportTable }), lang: "ar" });
    fireEvent.click(screen.getByRole("button", { name: "PDF" }));
    await waitFor(() => expect(exportTable).toHaveBeenCalledWith("pdf", table));
  });

  it("says why when the file cannot be made", async () => {
    const file = vi.fn(() => Promise.reject(new Error("boom")));
    renderApp(<ExportButtons file={file} />, { lang: "ar" });
    fireEvent.click(screen.getByRole("button", { name: "CSV" }));
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "CSV" })).toBeEnabled();
  });
});
