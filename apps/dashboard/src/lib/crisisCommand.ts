// covers: crisis management, first step (Yamen 2026-12-02): the head of the central room makes an intervention a
// national crisis (services/api/app/modules/crisis_command); until then the room writes down the instructions a
// committee or a body gives it. One source for every surface: the sync kinds «crisis_command» and
// «incoming_instruction» reload these queries.
import type { ApiClient } from "./api";
import { fetchExport, type ExportFormat } from "./exports";
import type { Download } from "./layersApi";

export const SOURCE_KINDS = [
  "local_committee",
  "regional_committee",
  "central_committee",
  "governor",
  "minister",
  "body",
  "other",
] as const;
export type SourceKind = (typeof SOURCE_KINDS)[number];
export const CHANNELS = ["phone", "radio", "fax", "message", "in_person"] as const;
export type Channel = (typeof CHANNELS)[number];

export interface Activation {
  id: string;
  incident_id: string;
  reference: string;
  reference_date: string;
  note: string | null;
  state: "active" | "ended";
  activated_by: string | null;
  activated_at: string;
  ended_by: string | null;
  ended_at: string | null;
  end_reason: string | null;
  /** Self-audit item 2: the national crisis axis it opened or joined. */
  axis_id?: string | null;
  axis_number?: string | null;
}

export interface CrisisCommand {
  active: Activation | null;
  history: Activation[];
  committee_gate: boolean;
  can_activate: boolean;
}

export interface InstructionInput {
  source_kind: SourceKind;
  source_name: string | null;
  given_by: string;
  channel: Channel;
  received_at: string;
  body: string;
  read_back: boolean;
  /** Self-audit item 3: the directive of the register written down (an axis' or the committee page's). */
  directive_id?: string | null;
  committee_directive_id?: string | null;
}

export interface Instruction extends InstructionInput {
  id: string;
  incident_id: string;
  gouvernorat_code: number | null;
  state: "active" | "archived";
  archive_reason: string | null;
  recorded_by: string | null;
  created_at: string;
  updated_by: string | null;
  updated_at: string;
}

/** Self-audit item 3: a directive of the one register (committee page, crisis axis, written down from a call). */
export interface RegisterEntry {
  id: string;
  source: "committee" | "axis" | "recorded";
  reference: string | null;
  axis_id: string | null;
  axis_number: string | null;
  incident_id: string | null;
  gouvernorat_codes: number[];
  title: string | null;
  body: string;
  issued_by: string | null;
  recorded_from?: SourceKind | null;
  issued_at: string;
  status: "issued" | "received" | "in_progress" | "done" | "failed" | "overridden" | "archived";
  progress: string | null;
  due_at: string | null;
  recordings: number;
  last_recorded_at: string | null;
}
export type RegisterState = "standing" | "all";

const S = "/api/v1/staff";
const enc = encodeURIComponent;

export const crisisCommandKeys = {
  all: ["crisis-command"] as const,
  command: (incidentId: string) => ["crisis-command", "command", incidentId] as const,
  instructions: (incidentId: string, q: string, archived: boolean) =>
    ["crisis-command", "instructions", incidentId, q, archived] as const,
  register: (state: RegisterState, q: string, axisId: string | null) =>
    ["crisis-command", "register", state, q, axisId] as const,
};

export function crisisCommandApi(api: ApiClient) {
  return {
    nationalCrisis: (incidentId: string, signal?: AbortSignal) =>
      api.request<CrisisCommand>(`${S}/incidents/${enc(incidentId)}/crisis-command`, { signal }),
    activateNationalCrisis: (incidentId: string, body: { reference: string; reference_date: string; note: string | null }) =>
      api.request<CrisisCommand>(`${S}/incidents/${enc(incidentId)}/crisis-command/activate`, { method: "POST", body }),
    endNationalCrisis: (incidentId: string, reason: string) =>
      api.request<CrisisCommand>(`${S}/incidents/${enc(incidentId)}/crisis-command/end`, {
        method: "POST",
        body: { reason },
      }),
    incomingInstructions: (incidentId: string, q: string, archived: boolean, signal?: AbortSignal) =>
      api.request<Instruction[]>(`${S}/incidents/${enc(incidentId)}/instructions`, {
        signal,
        query: { q: q || undefined, archived: archived || undefined },
      }),
    addInstruction: (incidentId: string, body: InstructionInput) =>
      api.request<Instruction>(`${S}/incidents/${enc(incidentId)}/instructions`, { method: "POST", body }),
    updateInstruction: (id: string, body: InstructionInput) =>
      api.request<Instruction>(`${S}/instructions/${enc(id)}`, { method: "PUT", body }),
    archiveInstruction: (id: string, reason: string) =>
      api.request<Instruction>(`${S}/instructions/${enc(id)}/archive`, { method: "POST", body: { reason } }),
    exportInstructions: (incidentId: string, format: ExportFormat, q: string, archived: boolean): Promise<Download> =>
      fetchExport(api, `${S}/incidents/${enc(incidentId)}/instructions/export`, format, "incoming-instructions", {
        query: { q: q || undefined, archived: archived || undefined },
      }),
    directiveRegister: (state: RegisterState, q: string, axisId: string | null, signal?: AbortSignal) =>
      api.request<RegisterEntry[]>(`${S}/directives/register`, {
        signal,
        query: { state, q: q || undefined, axis_id: axisId ?? undefined },
      }),
    exportDirectiveRegister: (format: ExportFormat, state: RegisterState, q: string, axisId: string | null): Promise<Download> =>
      fetchExport(api, `${S}/directives/register/export`, format, "directives-register", {
        query: { state, q: q || undefined, axis_id: axisId ?? undefined },
      }),
  };
}
