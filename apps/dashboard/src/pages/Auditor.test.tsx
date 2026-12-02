import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { Route, Routes } from "react-router";
import type { AuditNote, AuditSummary, InboxNote } from "../lib/auditor";
import { AuditorInbox } from "../components/AuditorInbox";
import { fakeApi, fakeAuth, renderApp } from "../test/render";
import { AuditorPage } from "./AuditorPage";
import { hasDashboardAccess, landingPath } from "../lib/roles";

const AUDITOR = {
  sub: "7a1c8e4a-1b2c-4d3e-8f90-a1b2c3d4e5f6",
  name: "Nour Auditor",
  realm_access: { roles: ["auditor"] },
  scope_level: "national",
};
const HEAD = {
  sub: "head-1",
  name: "Sami Head",
  realm_access: { roles: ["ops_manager"] },
  gouvernorat_code: "61",
};

const SUMMARY: AuditSummary = {
  hours: 24,
  changes: 12,
  by_op: [
    { key: "U", count: 7 },
    { key: "I", count: 3 },
    { key: "D", count: 2 },
  ],
  by_schema: [{ key: "inv", count: 9 }],
  deletes: [],
  accounts_changed: 1,
  permissions_changed: 2,
  teams_on_duty: 5,
  teams_ready: 4,
  resources_available: 30,
  resources_total: 40,
  signals: [
    { kind: "bulk_delete", at: "2026-11-17T08:12:00Z", title: "31 × item", detail: "م. ت", tab: "changes", params: { op: "D", table: "item" } },
  ],
};

const NOTE: AuditNote = {
  id: "n-1",
  kind: "recommendation",
  subject: "حذف بالجملة في المخزون",
  body: "نوصي بمراجعة عمليات الحذف.",
  change_id: null,
  gouvernorat_code: null,
  created_by_name: "Nour Auditor",
  created_at: "2026-11-17T09:00:00Z",
  recipients: [
    { account_id: "head-1", name: "Sami Head", roles: "ops_manager", gouvernorat_code: 61, delivered_at: "2026-11-17T09:00:00Z", opened_at: "2026-11-17T09:30:00Z", last_opened_at: "2026-11-17T09:30:00Z", opens: 1 },
    { account_id: "dep-1", name: "Ali Deputy", roles: "ops_manager", gouvernorat_code: 61, delivered_at: "2026-11-17T09:00:00Z", opened_at: null, last_opened_at: null, opens: 0 },
  ],
  opened: 1,
  total: 2,
};

const at = (pattern: string, el: React.ReactNode) => (
  <Routes>
    <Route path={pattern} element={el} />
    <Route path="*" element={null} />
  </Routes>
);

describe("the auditor's window (AU1)", () => {
  it("shows the summary and its signals, read-only", async () => {
    const api = fakeApi({ auditSummary: vi.fn(() => Promise.resolve(SUMMARY)) });
    renderApp(at("/auditor", <AuditorPage />), { api, auth: fakeAuth(AUDITOR), lang: "ar", path: "/auditor" });
    expect(await screen.findByText("حذف بالجملة")).toBeInTheDocument();
    expect(screen.getByText("قراءة فقط")).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "الملاحظات والتوصيات" })).toBeInTheDocument();
  });

  it("hides a tab the administrator withheld", async () => {
    const api = fakeApi({
      auditSummary: vi.fn(() => Promise.resolve(SUMMARY)),
      myFeatures: vi.fn(() => Promise.resolve({ granted: ["auditor"], hidden: ["auditor.log"], lent: {}, suspended: {} })),
    });
    renderApp(at("/auditor", <AuditorPage />), { api, auth: fakeAuth(AUDITOR), lang: "ar", path: "/auditor" });
    await screen.findByText("حذف بالجملة");
    await waitFor(() => expect(screen.queryByRole("tab", { name: "سجل العمليات" })).not.toBeInTheDocument());
    expect(screen.getByRole("tab", { name: "الحذف والتحيين" })).toBeInTheDocument();
  });

  it("shows who opened a note and who has not", async () => {
    const api = fakeApi({ auditNotes: vi.fn(() => Promise.resolve({ items: [NOTE] })) });
    renderApp(at("/auditor", <AuditorPage />), { api, auth: fakeAuth(AUDITOR), lang: "ar", path: "/auditor?tab=notes" });
    const card = (await screen.findByText(NOTE.subject)).closest("li") as HTMLElement;
    expect(within(card).getByText("فتحها 1 من 2")).toBeInTheDocument();
    expect(within(card).getByText("لم تُفتح بعد")).toBeInTheDocument();
    expect(within(card).getByText(/فُتحت/)).toBeInTheDocument();
  });
});

describe("the auditor's notes in «المراسلات»", () => {
  it("opens a note, which records the receipt", async () => {
    const note: InboxNote = { id: "n-1", kind: "recommendation" as const, subject: NOTE.subject, body: "", created_by_name: "Nour Auditor", created_at: NOTE.created_at, delivered_at: NOTE.created_at, opened_at: null };
    const inbox = { items: [note], unopened: 1 };
    const api = fakeApi({
      auditorInbox: vi.fn(() => Promise.resolve(inbox)),
      openAuditorNote: vi.fn(() => Promise.resolve({ ...note, body: NOTE.body, opened_at: "2026-11-17T10:00:00Z" })),
    });
    renderApp(<AuditorInbox />, { api, auth: fakeAuth(HEAD), lang: "ar" });
    expect(await screen.findByText("1 لم تُفتح", { exact: false })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "فتح" }));
    expect(await screen.findByText(NOTE.body)).toBeInTheDocument();
    expect(api.openAuditorNote).toHaveBeenCalledWith("n-1");
  });

  it("shows nothing when no note was sent to the caller", async () => {
    const api = fakeApi();
    const { container } = renderApp(<AuditorInbox />, { api, auth: fakeAuth(HEAD), lang: "ar" });
    await waitFor(() => expect(api.auditorInbox).toHaveBeenCalled());
    expect(container.querySelector(".auditor-inbox")).toBeNull();
  });
});

describe("an auditor account", () => {
  it("opens the dashboard on its window and nowhere else", () => {
    expect(hasDashboardAccess(["auditor"])).toBe(true);
    expect(landingPath(["auditor"])).toBe("/auditor");
    expect(landingPath(["auditor", "operator"])).toBe("/");
  });
});
