/**
 * AU1 (docs/phase-au/design-au.md): the auditor's window under `/api/v1/staff/auditor`, read-only, and the notes and
 * recommendations the auditor sends. Their recipients read them in «المراسلات» (`/api/v1/staff/auditor-notes`); the
 * first opening of each recipient is the receipt the auditor sees, with its date and time.
 */
import type { ApiClient } from "./api";
import type { Download } from "./layersApi";
import type { ActorKind, ChangeOp, ChangePage } from "./systemApi";

const S = "/api/v1/staff/auditor";
const INBOX = "/api/v1/staff/auditor-notes";

export const AUDITOR_TABS = [
  "summary",
  "changes",
  "accounts",
  "permissions",
  "readiness",
  "log",
  "notes",
] as const;
export type AuditorTab = (typeof AUDITOR_TABS)[number];

/** The catalogue key of each tab (the summary is the page itself). */
export const TAB_FEATURE: Record<AuditorTab, string> = {
  summary: "auditor",
  changes: "auditor.changes",
  accounts: "auditor.accounts",
  permissions: "auditor.permissions",
  readiness: "auditor.readiness",
  log: "auditor.log",
  notes: "auditor.notes",
};

export interface Count {
  key: string;
  count: number;
}

export interface AuditSignal {
  kind: "bulk_delete" | "night_grant" | "account_reenabled" | "no_ready_team";
  at: string | null;
  title: string;
  detail: string;
  tab: AuditorTab;
  params: Record<string, string>;
}

export interface RecentDelete {
  id: number;
  at: string;
  table: string;
  row_key: Record<string, unknown>;
  actor: string;
  actor_name: string | null;
}

export interface AuditSummary {
  hours: number;
  changes: number;
  by_op: Count[];
  by_schema: Count[];
  deletes: RecentDelete[];
  accounts_changed: number;
  permissions_changed: number;
  teams_on_duty: number;
  teams_ready: number;
  resources_available: number;
  resources_total: number;
  signals: AuditSignal[];
}

export interface AuditChangeFilters {
  op?: ChangeOp | "";
  schema?: string;
  table?: string;
  actor_kind?: ActorKind | "";
  request_id?: string;
  row?: string;
  from?: string;
  to?: string;
}

export interface AuditAccount {
  id: string;
  username: string;
  name: string;
  enabled: boolean;
  roles: string[];
  scope_level: "national" | "gouvernorat" | null;
  gouvernorat_code: number | null;
  mfa_configured: boolean;
  last_change_at: string | null;
  last_change: string | null;
}

export interface AuditAccountPage {
  items: AuditAccount[];
  next_cursor: string | null;
}

export interface AccountEvent {
  at: string;
  action: string;
  details: Record<string, unknown>;
  by: string | null;
}

export interface RuleRow {
  id: string;
  feature_key: string;
  feature: string;
  kind: string;
  effect: "grant" | "hide" | "suspend";
  target_kind: string;
  target: string;
  target_name: string | null;
  gouvernorat_code: number | null;
  reason: string;
  starts_at: string | null;
  ends_at: string | null;
  created_at: string;
  created_by_name: string | null;
  revoked_at: string | null;
  revoked_by_name: string | null;
  state: "in_force" | "ended" | "revoked" | "planned";
}

export interface AccountHistory {
  account: AuditAccount;
  events: AccountEvent[];
  rules: RuleRow[];
}

export interface AuditPermissions {
  days: number;
  rules: RuleRow[];
  stopped: RuleRow[];
}

export interface GouvernoratReadiness {
  code: number;
  name: string;
  teams_on_duty: number;
  teams_ready: number;
  teams_engaged: number;
  resources_total: number;
  resources_available: number;
  resources_assigned: number;
  resources_out_of_service: number;
}

export interface KindReadiness {
  kind: string;
  available: number;
  assigned: number;
  out_of_service: number;
}

export interface ReadinessChange {
  id: number;
  at: string;
  label: string | null;
  old: string | null;
  new: string | null;
  actor_name: string | null;
  actor_kind: ActorKind;
}

export interface AuditReadiness {
  gouvernorats: GouvernoratReadiness[];
  kinds: KindReadiness[];
  changes: ReadinessChange[];
}

export interface LogEntry {
  seq: number;
  at: string;
  actor_name: string | null;
  action: string;
  target: string | null;
  reason: string | null;
  details: Record<string, unknown>;
  gouvernorats: number[];
}

export interface LogPage {
  items: LogEntry[];
  next_cursor: string | null;
}

export type NoteKind = "note" | "recommendation";

export interface Receipt {
  account_id: string;
  name: string | null;
  roles: string | null;
  gouvernorat_code: number | null;
  delivered_at: string;
  opened_at: string | null;
  last_opened_at: string | null;
  opens: number;
}

export interface AuditNote {
  id: string;
  kind: NoteKind;
  subject: string;
  body: string;
  change_id: number | null;
  gouvernorat_code: number | null;
  created_by_name: string | null;
  created_at: string;
  recipients: Receipt[];
  opened: number;
  total: number;
}

export interface NoteIn {
  kind: NoteKind;
  subject: string;
  body: string;
  change_id?: number | null;
  recipients: string[];
}

export interface InboxNote {
  id: string;
  kind: NoteKind;
  subject: string;
  body: string;
  created_by_name: string | null;
  created_at: string;
  delivered_at: string;
  opened_at: string | null;
}

export interface InboxPage {
  items: InboxNote[];
  unopened: number;
}

const clean = (v: string | undefined | null) => (v && v.trim() ? v.trim() : undefined);

function changeQuery(f: AuditChangeFilters) {
  return {
    op: f.op || undefined,
    schema: clean(f.schema),
    table: clean(f.table),
    actor_kind: f.actor_kind || undefined,
    request_id: clean(f.request_id),
    row: clean(f.row),
    from: f.from ? `${f.from}T00:00:00` : undefined,
    to: f.to ? `${f.to}T23:59:59` : undefined,
  };
}

export const auditorKeys = {
  all: ["auditor"] as const,
  summary: (hours: number) => ["auditor", "summary", hours] as const,
  changes: (f: AuditChangeFilters) => ["auditor", "changes", f] as const,
  accounts: (f: Record<string, unknown>) => ["auditor", "accounts", f] as const,
  account: (id: string) => ["auditor", "account", id] as const,
  permissions: (days: number) => ["auditor", "permissions", days] as const,
  readiness: ["auditor", "readiness"] as const,
  log: (action: string) => ["auditor", "log", action] as const,
  notes: (unopened: boolean) => ["auditor", "notes", unopened] as const,
  inbox: ["auditor-inbox"] as const,
};

export function auditorApi(api: ApiClient) {
  return {
    auditSummary: (hours: number, signal?: AbortSignal) =>
      api.request<AuditSummary>(`${S}/summary`, { query: { hours }, signal }),
    auditChanges: (f: AuditChangeFilters, opts: { cursor?: string | null; signal?: AbortSignal } = {}) =>
      api.request<ChangePage>(`${S}/changes`, {
        query: { ...changeQuery(f), cursor: opts.cursor ?? undefined, limit: 50 },
        signal: opts.signal,
      }),
    auditExport: async (f: AuditChangeFilters): Promise<Download> => {
      const response = await api.requestRaw(`${S}/export`, { query: changeQuery(f), accept: "text/csv" });
      return { blob: await response.blob(), filename: `auditor-changes.csv` };
    },
    auditAccounts: (
      f: { gouvernorat?: number | null; role?: string; enabled?: boolean | null; q?: string; cursor?: string | null },
      signal?: AbortSignal,
    ) =>
      api.request<AuditAccountPage>(`${S}/accounts`, {
        query: {
          gouvernorat: f.gouvernorat ?? undefined,
          role: f.role || undefined,
          enabled: f.enabled ?? undefined,
          q: clean(f.q),
          cursor: f.cursor ?? undefined,
        },
        signal,
      }),
    auditAccountHistory: (id: string, signal?: AbortSignal) =>
      api.request<AccountHistory>(`${S}/accounts/${encodeURIComponent(id)}/history`, { signal }),
    auditPermissions: (days: number, signal?: AbortSignal) =>
      api.request<AuditPermissions>(`${S}/permissions`, { query: { days }, signal }),
    auditReadiness: (signal?: AbortSignal) => api.request<AuditReadiness>(`${S}/readiness`, { signal }),
    auditLog: (action: string, cursor: string | null, signal?: AbortSignal) =>
      api.request<LogPage>(`${S}/log`, {
        query: { action: clean(action), cursor: cursor ?? undefined, limit: 50 },
        signal,
      }),
    auditNotes: (unopened: boolean, signal?: AbortSignal) =>
      api.request<{ items: AuditNote[] }>(`${S}/notes`, { query: { unopened: unopened || undefined }, signal }),
    sendAuditNote: (body: NoteIn) => api.request<AuditNote>(`${S}/notes`, { method: "POST", body }),
    auditorInbox: (signal?: AbortSignal) => api.request<InboxPage>(INBOX, { signal }),
    openAuditorNote: (id: string) =>
      api.request<InboxNote>(`${INBOX}/${encodeURIComponent(id)}/open`, { method: "POST" }),
  };
}

/** The window opens to whoever holds the role «auditor» (the API still refuses it until the administrator grants it). */
export function canOpenAuditor(roles: readonly string[]): boolean {
  return roles.includes("auditor");
}
