import type { ApiClient } from "./api";

/**
 * OS4 (docs/phase-os4/design-os4.md, Yamen 2026-11-16): the swaps between agents, the open shifts and the attendance at
 * the start of a duty, a tab of the programmes. The named crew of a duty, the requests the head of the room approves,
 * the rules of the gouvernorat ([SIM] until the Office sends its own) and «who was on the vehicle» on a day. The system
 * administrator reveals or withholds the whole idea from the permissions page (feature «schedule_exchange»).
 */

export const POSTS = [
  "leader",
  "driver",
  "medic",
  "firefighter",
  "diver",
  "operator",
  "other",
] as const;
export type Post = (typeof POSTS)[number];
export type ExchangeStatus =
  | "asked"
  | "accepted"
  | "approved"
  | "refused"
  | "declined"
  | "cancelled"
  | "expired"
  | "open"
  | "filled"
  | "withdrawn";
export type CheckinState =
  | "present"
  | "late_in"
  | "upcoming"
  | "pending"
  | "late"
  | "absent";

export const STATUS_TONE: Readonly<Record<ExchangeStatus, string>> = {
  asked: "amber",
  accepted: "orange",
  approved: "green",
  refused: "red",
  declined: "slate",
  cancelled: "slate",
  expired: "slate",
  open: "orange",
  filled: "green",
  withdrawn: "slate",
};
export const CHECKIN_TONE: Readonly<Record<CheckinState, string>> = {
  present: "green",
  late_in: "amber",
  upcoming: "slate",
  pending: "navy",
  late: "orange",
  absent: "red",
};

export interface ExchangeRules {
  approval: "room_chief" | "auto";
  min_rest_h: number;
  max_swaps_month: number;
  notice_h: number;
  volunteers_fill: boolean;
  widen_after_min: number;
  checkin_method: "code" | "place" | "code_or_place";
  checkin_radius_m: number;
  late_after_min: number;
  absent_after_min: number;
}

export interface ExchangeRulesOut extends ExchangeRules {
  gouvernorat_code: number;
  simulated: boolean;
  updated_by_name: string | null;
  updated_at: string | null;
  can_edit: boolean;
}

export interface AgentBrief {
  id: string;
  name: string;
  matricule: string;
  unit_id: string | null;
  skills: string[];
}

export interface Attendance {
  state: CheckinState;
  method: string | null;
  checked_at: string | null;
  by_name: string | null;
  late_alerted_at: string | null;
}

export interface CrewSlot {
  id: string;
  position: number;
  post: Post;
  skill_key: string | null;
  skill_name: string | null;
  resource_id: string | null;
  resource_label: string | null;
  agent: AgentBrief | null;
  planned_agent: AgentBrief | null;
  changed_kind: "swap" | "open" | "edit" | null;
  changed_by_name: string | null;
  changed_at: string | null;
  attendance: Attendance | null;
  live_request: string | null;
}

export interface Duty {
  item_id: string;
  period_id: string;
  period_status: string;
  title: string;
  on_date: string;
  starts_at: string;
  ends_at: string;
  unit_id: string | null;
  unit_name: string | null;
  slots: CrewSlot[];
}

export interface Signup {
  agent: AgentBrief;
  signed_at: string;
  reasons: string[];
  proposed: boolean;
}

export interface ExchangeRequest {
  id: string;
  kind: "swap" | "open";
  status: ExchangeStatus;
  gouvernorat_code: number;
  slot_id: string;
  item_id: string;
  post: Post;
  skill_key: string | null;
  resource_label: string | null;
  unit_name: string | null;
  starts_at: string;
  ends_at: string;
  from_agent: AgentBrief | null;
  to_agent: AgentBrief | null;
  any_agent: boolean;
  reason: string;
  asked_by_name: string | null;
  asked_at: string;
  accepted_at: string | null;
  decided_by_name: string | null;
  decided_at: string | null;
  decision_reason: string | null;
  widened_at: string | null;
  reasons: string[];
  signups: Signup[];
  proposed: string | null;
}

export interface ExchangeOverview {
  gouvernorat_code: number;
  rules: ExchangeRulesOut;
  requests: ExchangeRequest[];
  duties: Duty[];
  counts: Record<string, number>;
  can_approve: boolean;
  can_post: boolean;
  can_crew: boolean;
  can_mark: boolean;
}

export interface SlotBody {
  post: Post;
  skill_key?: string | null;
  resource_id?: string | null;
  agent_id?: string | null;
}

export interface StatsRow {
  unit_id: string | null;
  unit_name: string | null;
  posts_due: number;
  confirmed: number;
  late: number;
  swaps: number;
  open_shifts: number;
  filled_minutes_avg: number | null;
}

export interface ExchangeStats {
  gouvernorat_code: number;
  month: string;
  rows: StatsRow[];
}

export interface CrewLog {
  on_date: string;
  resource_id: string | null;
  resource_label: string | null;
  agent: AgentBrief | null;
  duties: Duty[];
  shifts: {
    leader_name: string | null;
    crew: string[];
    started_at: string;
    ended_at: string | null;
  }[];
  missions: {
    assignment_id: string;
    incident_id: string;
    reference: string | null;
    category: string | null;
    created_at: string;
  }[];
  requests: ExchangeRequest[];
}

export interface StationCode {
  unit_id: string;
  unit_name: string;
  on_date: string;
  code: string;
  qr_svg: string;
}

const X = "/api/v1/staff/schedule/exchange";
const enc = encodeURIComponent;

export const exchangeKeys = {
  all: ["shift-exchange"] as const,
  overview: (g: number | null, on: string, days: number) =>
    ["shift-exchange", "overview", g, on, days] as const,
  agents: (g: number | null, unit: string | null) =>
    ["shift-exchange", "agents", g, unit] as const,
  stats: (g: number | null, month: string) =>
    ["shift-exchange", "stats", g, month] as const,
  log: (on: string, resource: string | null, agent: string | null) =>
    ["shift-exchange", "log", on, resource, agent] as const,
  code: (unit: string, on: string) =>
    ["shift-exchange", "code", unit, on] as const,
};

export function shiftExchangeApi(api: ApiClient) {
  return {
    exchangeOverview: (
      q: { gouvernorat: number | null; on: string; days: number },
      signal?: AbortSignal,
    ) =>
      api.request<ExchangeOverview>(X, {
        signal,
        query: {
          gouvernorat_code: q.gouvernorat ?? undefined,
          on: q.on,
          days: q.days,
        },
      }),
    approveExchange: (
      id: string,
      body: { agent_id?: string | null; reason?: string },
    ) =>
      api.request<ExchangeRequest>(`${X}/requests/${enc(id)}/approve`, {
        method: "POST",
        body,
      }),
    refuseExchange: (id: string, reason: string) =>
      api.request<ExchangeRequest>(`${X}/requests/${enc(id)}/refuse`, {
        method: "POST",
        body: { reason },
      }),
    withdrawOpenShift: (id: string) =>
      api.request<ExchangeRequest>(`${X}/requests/${enc(id)}/withdraw`, {
        method: "POST",
      }),
    postOpenShift: (slotId: string, reason: string) =>
      api.request<ExchangeRequest>(`${X}/open`, {
        method: "POST",
        body: { slot_id: slotId, reason },
      }),
    saveCrew: (itemId: string, slots: SlotBody[]) =>
      api.request<Duty>(`${X}/items/${enc(itemId)}/slots`, {
        method: "PUT",
        body: { slots },
      }),
    rotateCrews: (periodId: string, cycleDays: number) =>
      api.request<{ filled: number; skipped: number }>(
        `${X}/periods/${enc(periodId)}/rotate`,
        {
          method: "POST",
          body: { cycle_days: cycleDays },
        },
      ),
    exchangeAgents: (
      gouvernorat: number | null,
      unit: string | null,
      signal?: AbortSignal,
    ) =>
      api.request<AgentBrief[]>(`${X}/agents`, {
        signal,
        query: {
          gouvernorat_code: gouvernorat ?? undefined,
          unit_id: unit ?? undefined,
        },
      }),
    saveExchangeRules: (code: number, body: ExchangeRules) =>
      api.request<ExchangeRulesOut>(`${X}/rules/${code}`, {
        method: "PUT",
        body,
      }),
    markAttendance: (slotId: string, state: "present" | "absent") =>
      api.request<Duty>(`${X}/attendance/${enc(slotId)}`, {
        method: "POST",
        body: { state },
      }),
    exchangeStats: (
      gouvernorat: number | null,
      month: string,
      signal?: AbortSignal,
    ) =>
      api.request<ExchangeStats>(`${X}/stats`, {
        signal,
        query: { gouvernorat_code: gouvernorat ?? undefined, month },
      }),
    stationCode: (unit: string, on: string, signal?: AbortSignal) =>
      api.request<StationCode>(`${X}/station-code/${enc(unit)}`, {
        signal,
        query: { on },
      }),
    crewLog: (
      q: { on: string; resource: string | null; agent: string | null },
      signal?: AbortSignal,
    ) =>
      api.request<CrewLog>(`${X}/crew-log`, {
        signal,
        query: {
          on: q.on,
          resource_id: q.resource ?? undefined,
          agent_id: q.agent ?? undefined,
        },
      }),
  };
}

/** The local time of an instant, HH:MM in Tunis. */
export function tunisTime(iso: string): string {
  return new Intl.DateTimeFormat("en-GB", {
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "Africa/Tunis",
  }).format(new Date(iso));
}

/** Requests waiting for the head of the room: a swap both agents agreed, an open shift with an eligible signup. */
export function toDecide(r: ExchangeRequest): boolean {
  return (
    (r.kind === "swap" && r.status === "accepted") ||
    (r.kind === "open" && r.status === "open" && r.proposed !== null)
  );
}
