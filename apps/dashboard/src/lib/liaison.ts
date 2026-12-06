/**
 * Informing the partner bodies by phone (OS20, docs/phase-os20/design-os20.md): types and calls of
 * `/api/v1/staff/liaison`. The level of a report (1: handled in the room; 2: bodies informed), the contact system
 * (central and regional), the bodies informed of a report with their calls, the follow-ups and the history.
 * The link with the bodies is the phone only: the room calls from its softphone or dials by hand, then records.
 */
import type { ApiClient } from "./api";
import { fetchExport, type ExportFormat } from "./exports";
import type { Download } from "./layersApi";
import type { IconName, Tone } from "../components/Icon";

export type LiaisonCategory =
  | "civil"
  | "security"
  | "ministry"
  | "regional"
  | "public"
  | "international";
export const LIAISON_CATEGORIES: readonly LiaisonCategory[] = [
  "civil",
  "security",
  "ministry",
  "regional",
  "public",
  "international",
];
export type CallResult = "answered" | "no_answer" | "busy" | "wrong_number";
export const CALL_RESULTS: readonly CallResult[] = [
  "answered",
  "no_answer",
  "busy",
  "wrong_number",
];
/** Minutes after which the room is reminded to call back (0: no reminder). */
export const FOLLOW_UP_MINUTES = [0, 5, 10, 15, 30] as const;

export interface LiaisonPoint {
  lat: number;
  lon: number;
}

export interface Official {
  id: string;
  body_id: string;
  name: string;
  role: string | null;
  phones: string[];
  email: string | null;
  duty: string | null;
  position: number;
  status: string;
  updated_at: string;
  updated_by_name: string | null;
}

export interface ContactBody {
  id: string;
  gouvernorat_code: number | null;
  category: LiaisonCategory;
  kind: "internal" | "external";
  agency: string | null;
  name: string;
  domain: string | null;
  address: string | null;
  location: LiaisonPoint | null;
  public_phone: string | null;
  status: "active" | "archived";
  created_by_name: string | null;
  updated_at: string;
  updated_by_name: string | null;
  version: number;
  editable: boolean;
  officials: Official[];
  /** Officials archived from this body: kept with their history, restored from the contact system. */
  archived_officials?: Official[];
  /** OS20-1: how the body is reached (phone by default). */
  channel?: Channel;
  /** Crisis management (0148): contacted by phone (the default) or working inside the platform; the sysadmin sets it. */
  mode?: BodyMode;
  /** Partner app (0173): the body's own colour inside the royal frame of «ء-حماية شريك»; null keeps the frame's navy. */
  colour?: BodyColour | null;
  mode_changed_by_name?: string | null;
  mode_changed_at?: string | null;
  /** Phase 3c (0152): the most accounts the body may hold at once, set with its accounts manager. */
  accounts_cap?: number | null;
  /** Self-audit item 9: the institution this body is; its address, position and phone follow the institution. */
  org_id?: string | null;
  org_name?: string | null;
  /** Report 15 (ح4): an international body's country (ISO alpha-2) and its diplomatic contact. */
  country?: string | null;
  diplomatic_contact?: string | null;
}

export type BodyMode = "contacted" | "inside";

export interface OfficialBody {
  name: string;
  role?: string | null;
  phones: string[];
  email?: string | null;
  duty?: string | null;
  position?: number;
}

export interface ContactBodyIn {
  gouvernorat_code?: number | null;
  category: LiaisonCategory;
  kind?: "internal" | "external";
  name: string;
  domain?: string | null;
  address?: string | null;
  location?: LiaisonPoint | null;
  public_phone?: string | null;
  officials?: OfficialBody[];
  origin_incident_id?: string | null;
  org_id?: string | null;
  country?: string | null;
  diplomatic_contact?: string | null;
}

/** An official's edit: `updated_at` is the last update the screen read (another edit since answers 409). */
export interface OfficialPatch {
  name?: string;
  role?: string | null;
  phones?: string[];
  email?: string | null;
  duty?: string | null;
  updated_at: string;
}

export interface ContactBodyPatch {
  category?: LiaisonCategory;
  name?: string;
  domain?: string | null;
  address?: string | null;
  public_phone?: string | null;
  /** Self-audit item 9: link the body to its institution, or unlink it (null). */
  org_id?: string | null;
  country?: string | null;
  diplomatic_contact?: string | null;
  colour?: BodyColour | null;
  version: number;
}

/** Partner app (0173): the colours a body may take, the same list as the server's check. */
export const BODY_COLOURS = ["navy", "teal", "green", "amber", "purple", "sky", "orange", "pink", "slate"] as const;
export type BodyColour = (typeof BODY_COLOURS)[number];

export interface LiaisonCall {
  id: string;
  incident_id: string;
  party_id: string;
  body_name: string;
  official_id: string | null;
  official_name: string | null;
  number: string;
  via: "softphone" | "manual";
  telephony_call_id: string | null;
  duration_s: number | null;
  result: CallResult;
  asked: string | null;
  promised: string | null;
  eta_min: number | null;
  note: string | null;
  follow_up_at: string | null;
  follow_up_done_at: string | null;
  follow_up_due: boolean;
  by_name: string | null;
  at: string;
  incident_title?: string | null;
  incident_category?: string | null;
}

export interface Party {
  id: string;
  body_id: string;
  official_id: string | null;
  body_name: string;
  official_name: string | null;
  official_role: string | null;
  phones: string[];
  public_phone: string | null;
  agency: string | null;
  category: LiaisonCategory | null;
  suggested: boolean;
  reason: string | null;
  added_by_name: string | null;
  added_at: string;
  removed_at: string | null;
  last_result: CallResult | null;
  calls: LiaisonCall[];
  /** OS20-1: the body's channel ("phone" when the automatic link is hidden for this user or stopped). */
  channel?: Channel;
  share?: Share | null;
}

export interface Suggestion {
  agency: string;
  kind: "internal" | "external";
  body_id: string | null;
  name: string;
  public_phone: string | null;
  reason: { ar: string; fr: string };
  missing: boolean;
  in_report: boolean;
}

export interface IncidentLiaison {
  incident_id: string;
  gouvernorat_code: number | null;
  level: {
    level: 1 | 2;
    note: string | null;
    set_by_name: string | null;
    set_at: string;
  } | null;
  parties: Party[];
  suggestions: Suggestion[];
}

export interface UsedBefore {
  body_id: string;
  official_id: string | null;
  body_name: string;
  official_name: string | null;
  times: number;
  last_incident_id: string;
  last_at: string;
}

export interface HistoryParty {
  body_id: string;
  official_id: string | null;
  body_name: string;
  official_name: string | null;
  official_role: string | null;
  last_result: CallResult | null;
  calls: number;
}

export interface HistoryRow {
  incident_id: string;
  title: string | null;
  category: string;
  gouvernorat_code: number | null;
  status: string;
  opened_at: string;
  level: 1 | 2 | null;
  parties: HistoryParty[];
}

export interface PickerData {
  suggestions: Suggestion[];
  used_before: UsedBefore[];
  history: HistoryRow[];
}

export interface PartyPick {
  body_id: string;
  official_id?: string | null;
  suggested?: boolean;
  reason?: string | null;
}

export interface CallBody {
  official_id?: string | null;
  number: string;
  via: "softphone" | "manual";
  telephony_call_id?: string | null;
  result: CallResult;
  asked?: string | null;
  promised?: string | null;
  eta_min?: number | null;
  note?: string | null;
  follow_up_min?: number;
}

export interface BodyFilter {
  gouvernorat?: number | null;
  category?: LiaisonCategory | "";
  q?: string;
  /** The archive: bodies archived from the contact system, to restore. */
  archived?: boolean;
}

const CATEGORY_LOOK: Record<LiaisonCategory, { icon: IconName; tone: Tone }> = {
  civil: { icon: "localFireDepartment", tone: "red" },
  security: { icon: "policy", tone: "green" },
  ministry: { icon: "apartment", tone: "purple" },
  regional: { icon: "hub", tone: "teal" },
  public: { icon: "groups", tone: "amber" },
  international: { icon: "public", tone: "sky" },
};

export function categoryLook(category: LiaisonCategory | null | undefined): {
  icon: IconName;
  tone: Tone;
} {
  return (
    (category && CATEGORY_LOOK[category]) || { icon: "call", tone: "slate" }
  );
}

export const RESULT_TONE: Record<CallResult, Tone> = {
  answered: "green",
  no_answer: "amber",
  busy: "orange",
  wrong_number: "red",
};

/** The number to call for a party: the official's first phone, else the body's public number. */
export function partyNumber(
  party: Pick<Party, "phones" | "public_phone">,
): string | null {
  return party.phones[0] ?? party.public_phone ?? null;
}

/** Bodies whose name, field, address or officials hold the words come first; the others keep their order. */
export function rankBodies(
  bodies: ContactBody[],
  query: string,
  first: ReadonlySet<string>,
): ContactBody[] {
  const q = query.trim().toLowerCase();
  const hit = (b: ContactBody) =>
    !q ||
    [
      b.name,
      b.domain,
      b.address,
      ...b.officials.flatMap((o) => [o.name, o.role, ...o.phones]),
    ]
      .filter(Boolean)
      .some((s) => String(s).toLowerCase().includes(q));
  const score = (b: ContactBody) =>
    (q && hit(b) ? 2 : 0) + (first.has(b.id) ? 1 : 0);
  return bodies
    .map((b, i) => ({ b, i, s: score(b) }))
    .filter(({ b }) => !q || hit(b))
    .sort((x, y) => y.s - x.s || x.i - y.i)
    .map(({ b }) => b);
}

// ---------------------------------------------------------------- OS20-1: the automatic link

/**
 * How a body is reached: its system both ways, notification only, the simulated partner, the phone, or (0172) its
 * members' app «ء-حماية شريك» when the body is inside the platform without an automatic link. ``app`` is read, never
 * chosen in an agreement (not in {@link CHANNELS}).
 */
export type Channel = "two_way" | "notify" | "trial" | "phone" | "app";
export const CHANNELS: readonly Channel[] = [
  "two_way",
  "notify",
  "trial",
  "phone",
];
export const CHANNEL_TONE: Record<Channel, Tone> = {
  two_way: "green",
  notify: "teal",
  trial: "amber",
  phone: "slate",
  app: "navy",
};
/** The channels whose shares carry short messages both ways. */
export const TALKING: readonly Channel[] = ["two_way", "trial", "app"];
export type ShareField =
  | "kind"
  | "location"
  | "time"
  | "casualties"
  | "means"
  | "description"
  | "warnings"
  | "photos"
  | "reporter";
export const SHARE_FIELDS: readonly ShareField[] = [
  "kind",
  "location",
  "time",
  "casualties",
  "means",
  "description",
  "warnings",
  "photos",
  "reporter",
];
/** Always sent: what any body needs to act. */
export const ALWAYS_FIELDS: readonly ShareField[] = [
  "kind",
  "location",
  "time",
];
/** Personal data: sent only with a written reason, when the agreement allows it. */
export const PERSONAL_FIELDS: readonly ShareField[] = ["photos", "reporter"];
export type Rule = "send" | "reason" | "never";
export type ShareState =
  | "pending"
  | "received"
  | "accepted"
  | "en_route"
  | "on_scene"
  | "declined";
export const SHARE_STAGES: readonly ShareState[] = [
  "pending",
  "received",
  "accepted",
  "en_route",
  "on_scene",
];

export interface ShareMessage {
  id: string;
  direction: "out" | "in";
  text: string;
  by_name: string | null;
  at: string;
  received_at: string | null;
}

export interface Share {
  id: string;
  channel: Channel;
  fields: ShareField[];
  reason: string | null;
  note: string | null;
  state: ShareState;
  sent_at: string;
  received_at: string | null;
  accepted_at: string | null;
  means: string | null;
  eta_at: string | null;
  en_route_at: string | null;
  on_scene_at: string | null;
  declined_at: string | null;
  declined_reason: string | null;
  attempts: number;
  /** No receipt after the agreement's attempts or window: call the body now. */
  call_now: boolean;
  simulated: boolean;
  by_name: string | null;
  messages: ShareMessage[];
  /** Hand-over (0175): the room handed the report over to the body (what, and when). */
  purpose?: "inform" | "handover";
  handover_what?: HandoverWhat | null;
  handed_at?: string | null;
}

/** Hand-over (0175): what is handed over between the room and the bodies, in its order. */
export const HANDOVER_WHATS = ["injured", "fire", "scene", "other"] as const;
export type HandoverWhat = (typeof HANDOVER_WHATS)[number];

export interface ShareOffer {
  channel: Channel;
  profile: Partial<Record<ShareField, Rule>>;
  preview: Record<string, unknown>;
}

export interface ShareIn {
  fields: ShareField[];
  reason?: string | null;
  note?: string | null;
}

export interface Agreement {
  body_id: string;
  channel: Channel;
  reference: string | null;
  signed_on: string | null;
  endpoint: string | null;
  key_id: string | null;
  key_expires_on: string | null;
  key_expiring: boolean;
  profile: Partial<Record<ShareField, Rule>>;
  receipt_window_s: number;
  attempts: number;
  tested_at: string | null;
  test_ok: boolean | null;
  test_detail: string | null;
  updated_at: string | null;
  updated_by_name: string | null;
  version: number;
  sent_30d: number;
  received_30d: number;
  receipt_s: number | null;
}

export interface AgreementIn {
  channel: Channel;
  reference: string | null;
  signed_on: string | null;
  endpoint: string | null;
  key_expires_on: string | null;
  profile: Partial<Record<ShareField, Rule>>;
  receipt_window_s: number;
  attempts: number;
  version: number;
}

export interface AgreementKey {
  key_id: string;
  secret: string;
  agreement: Agreement;
}

export type InboundState = "new" | "created" | "linked" | "declined";
/** «ء-حماية شريك» (0172): the asked body's answer to a request between two bodies (the steps of a share). */
export type AnswerState =
  | "received"
  | "accepted"
  | "en_route"
  | "on_scene"
  | "declined";

export interface Inbound {
  id: string;
  body_id: string;
  body_name: string;
  channel: Channel;
  kind: "incident" | "support" | "handover";
  /** Hand-over (0175): what the body hands over. */
  handover_what?: HandoverWhat | null;
  category: string | null;
  title: string;
  description: string | null;
  address: string | null;
  location: LiaisonPoint | null;
  their_ref: string | null;
  received_at: string;
  state: InboundState;
  decided_at: string | null;
  decided_by_name: string | null;
  report_id: string | null;
  incident_id: string | null;
  decline_reason: string | null;
  simulated: boolean;
  nearby_incident_id: string | null;
  nearby_title: string | null;
  nearby_distance_m: number | null;
  /** «ء-حماية شريك» (0172): a request between two bodies, which the room follows. */
  to_body_id?: string | null;
  to_body_name?: string | null;
  from_name?: string | null;
  answer_state?: AnswerState | null;
  answer_means?: string | null;
  answer_reason?: string | null;
  answered_by_name?: string | null;
  messages?: {
    id: string;
    direction: "in" | "out";
    text: string;
    by_name: string | null;
    at: string;
  }[];
}

export interface SimOffer {
  body_id: string;
  kind: "incident" | "support";
  title: string;
  description?: string | null;
  location?: { lat: number; lon: number } | null;
}

export type Delivery =
  | "pending"
  | "received"
  | "refused"
  | "accepted"
  | "stale";
export const DELIVERY_TONE: Record<Delivery, Tone> = {
  pending: "amber",
  received: "green",
  accepted: "green",
  refused: "red",
  stale: "slate",
};

export interface ExchangeRow {
  id: string;
  at: string;
  direction: "out" | "in";
  body_id: string | null;
  body_name: string | null;
  channel: Channel | null;
  event: string;
  incident_id: string | null;
  incident_title: string | null;
  delivery: Delivery;
  signature_ok: boolean | null;
  attempts: number;
  simulated: boolean;
  error: string | null;
  by_name: string | null;
}

export interface ExchangeDetail extends ExchangeRow {
  idempotency_key: string;
  payload: Record<string, unknown>;
  received_at: string | null;
}

export interface ExchangeFilter {
  direction: "out" | "in" | "";
  delivery: Delivery | "";
  days: number;
}

// Crisis management, phase 3 (0150): the accounts of a body inside the platform.
export type BodyAccountStatus = "pending" | "active" | "suspended" | "refused";
export const BODY_ACCOUNT_STATUSES: readonly BodyAccountStatus[] = [
  "pending",
  "active",
  "suspended",
  "refused",
];

export interface BodyAccount {
  id: string;
  body_id: string;
  body_name: string;
  body_mode: BodyMode;
  full_name: string;
  username: string;
  email: string | null;
  phone: string | null;
  title: string | null;
  sub_unit: string | null;
  status: BodyAccountStatus;
  reason: string | null;
  requested_by_name: string | null;
  requested_at: string;
  decided_by_name: string | null;
  decided_at: string | null;
  updated_at: string;
  /** Phase 3c (0152): the body's accounts manager, and who entered the member. */
  manager?: boolean;
  manager_proposed_by?: string | null;
  manager_named_by_name?: string | null;
  manager_named_at?: string | null;
  requested_via?: "room" | "manager";
}

/** The list a body's accounts manager keeps, with the cap (waiting and active accounts count). */
export interface BodyMembers {
  body_id: string;
  body_name: string;
  cap: number | null;
  used: number;
  items: BodyAccount[];
}

export interface AccountsManagerIn {
  account_id: string;
  cap: number;
  proposed_by: string;
}

export interface BodyAccountIn {
  full_name: string;
  username: string;
  email?: string | null;
  phone?: string | null;
  title?: string | null;
  sub_unit?: string | null;
}

export const liaisonKeys = {
  all: ["liaison"] as const,
  bodyAccounts: (bodyId: string) =>
    ["liaison", "body-accounts", bodyId] as const,
  bodyAccountQueue: (status: BodyAccountStatus | "", q: string) =>
    ["liaison", "body-accounts", "queue", status, q] as const,
  bodies: (filter: BodyFilter) => ["liaison", "bodies", filter] as const,
  body: (id: string) => ["liaison", "body", id] as const,
  incident: (id: string) => ["liaison", "incident", id] as const,
  picker: (id: string) => ["liaison", "picker", id] as const,
  followUps: (incidentId?: string) =>
    ["liaison", "follow-ups", incidentId ?? ""] as const,
  calls: (result: CallResult | "") => ["liaison", "calls", result] as const,
  history: (level: number | "") => ["liaison", "history", level] as const,
  agreement: (bodyId: string) => ["liaison", "agreement", bodyId] as const,
  offer: (partyId: string) => ["liaison", "offer", partyId] as const,
  inbox: (state: InboundState | "", q: string) =>
    ["liaison", "inbox", state, q] as const,
  exchange: (filter: ExchangeFilter) =>
    ["liaison", "exchange", filter] as const,
  exchangeDetail: (id: string) => ["liaison", "exchange-detail", id] as const,
};

const L = "/api/v1/staff/liaison";
const enc = encodeURIComponent;

export function liaisonApi(api: ApiClient) {
  return {
    liaisonBodies: (filter: BodyFilter, signal?: AbortSignal) =>
      api.request<ContactBody[]>(`${L}/bodies`, {
        query: {
          gouvernorat: filter.gouvernorat ?? undefined,
          category: filter.category || undefined,
          q: filter.q?.trim() || undefined,
          archived: filter.archived || undefined,
        },
        signal,
      }),
    liaisonBodyAccounts: (bodyId: string, signal?: AbortSignal) =>
      api.request<BodyAccount[]>(`${L}/bodies/${enc(bodyId)}/accounts`, {
        signal,
      }),
    liaisonRequestBodyAccount: (bodyId: string, body: BodyAccountIn) =>
      api.request<BodyAccount>(`${L}/bodies/${enc(bodyId)}/accounts`, {
        method: "POST",
        body,
      }),
    liaisonBodyAccountQueue: (
      status: BodyAccountStatus | "",
      q: string,
      signal?: AbortSignal,
    ) =>
      api.request<BodyAccount[]>(`${L}/body-accounts`, {
        query: { status: status || undefined, q: q || undefined },
        signal,
      }),
    liaisonExportBodyAccounts: (
      status: BodyAccountStatus | "",
      q: string,
      format: ExportFormat,
    ): Promise<Download> =>
      fetchExport(api, `${L}/body-accounts/export`, format, "body-accounts", {
        query: { status: status || undefined, q: q || undefined },
      }),
    liaisonApproveBodyAccount: (id: string) =>
      api.request<{ account: BodyAccount; temporary_password: string }>(
        `${L}/body-accounts/${enc(id)}/approve`,
        {
          method: "POST",
          body: {},
        },
      ),
    liaisonRefuseBodyAccount: (id: string, reason: string) =>
      api.request<BodyAccount>(`${L}/body-accounts/${enc(id)}/refuse`, {
        method: "POST",
        body: { reason },
      }),
    liaisonSuspendBodyAccount: (id: string, reason: string) =>
      api.request<BodyAccount>(`${L}/body-accounts/${enc(id)}/suspend`, {
        method: "POST",
        body: { reason },
      }),
    liaisonReactivateBodyAccount: (id: string) =>
      api.request<BodyAccount>(`${L}/body-accounts/${enc(id)}/reactivate`, {
        method: "POST",
        body: {},
      }),
    liaisonNameAccountsManager: (bodyId: string, body: AccountsManagerIn) =>
      api.request<BodyMembers>(`${L}/bodies/${enc(bodyId)}/accounts-manager`, {
        method: "PUT",
        body,
      }),
    liaisonWithdrawAccountsManager: (bodyId: string) =>
      api.request<BodyMembers>(`${L}/bodies/${enc(bodyId)}/accounts-manager`, {
        method: "DELETE",
      }),
    liaisonBodyMode: (id: string, mode: BodyMode, reason: string) =>
      api.request<ContactBody>(`${L}/bodies/${enc(id)}/mode`, {
        method: "PUT",
        body: { mode, reason },
      }),
    liaisonBody: (id: string, signal?: AbortSignal) =>
      api.request<ContactBody>(`${L}/bodies/${enc(id)}`, { signal }),
    liaisonCreateBody: (body: ContactBodyIn) =>
      api.request<ContactBody>(`${L}/bodies`, { method: "POST", body }),
    liaisonPatchBody: (id: string, body: ContactBodyPatch) =>
      api.request<ContactBody>(`${L}/bodies/${enc(id)}`, {
        method: "PATCH",
        body,
      }),
    liaisonArchiveBody: (id: string) =>
      api.request<ContactBody>(`${L}/bodies/${enc(id)}/archive`, {
        method: "POST",
      }),
    liaisonRestoreBody: (id: string) =>
      api.request<ContactBody>(`${L}/bodies/${enc(id)}/restore`, {
        method: "POST",
      }),
    liaisonAddOfficial: (bodyId: string, body: OfficialBody) =>
      api.request<Official>(`${L}/bodies/${enc(bodyId)}/officials`, {
        method: "POST",
        body,
      }),
    liaisonPatchOfficial: (id: string, body: OfficialPatch) =>
      api.request<Official>(`${L}/officials/${enc(id)}`, {
        method: "PATCH",
        body,
      }),
    liaisonArchiveOfficial: (id: string) =>
      api.request<undefined>(`${L}/officials/${enc(id)}`, { method: "DELETE" }),
    liaisonRestoreOfficial: (id: string) =>
      api.request<Official>(`${L}/officials/${enc(id)}/restore`, {
        method: "POST",
      }),
    liaisonIncident: (incidentId: string, signal?: AbortSignal) =>
      api.request<IncidentLiaison>(`${L}/incidents/${enc(incidentId)}`, {
        signal,
      }),
    liaisonSetLevel: (incidentId: string, level: 1 | 2) =>
      api.request<IncidentLiaison>(`${L}/incidents/${enc(incidentId)}/level`, {
        method: "PUT",
        body: { level },
      }),
    liaisonPicker: (incidentId: string, signal?: AbortSignal) =>
      api.request<PickerData>(`${L}/incidents/${enc(incidentId)}/picker`, {
        signal,
      }),
    liaisonAddParties: (incidentId: string, parties: PartyPick[]) =>
      api.request<IncidentLiaison>(
        `${L}/incidents/${enc(incidentId)}/parties`,
        {
          method: "POST",
          body: { parties },
        },
      ),
    liaisonRemoveParty: (incidentId: string, partyId: string) =>
      api.request<IncidentLiaison>(
        `${L}/incidents/${enc(incidentId)}/parties/${enc(partyId)}`,
        {
          method: "DELETE",
        },
      ),
    liaisonAddCall: (incidentId: string, partyId: string, body: CallBody) =>
      api.request<LiaisonCall>(
        `${L}/incidents/${enc(incidentId)}/parties/${enc(partyId)}/calls`,
        {
          method: "POST",
          body,
        },
      ),
    liaisonFollowUps: (incidentId?: string, signal?: AbortSignal) =>
      api.request<LiaisonCall[]>(`${L}/follow-ups`, {
        query: { incident_id: incidentId },
        signal,
      }),
    liaisonFollowUpDone: (callId: string) =>
      api.request<LiaisonCall>(`${L}/calls/${enc(callId)}/follow-up-done`, {
        method: "POST",
      }),
    liaisonCalls: (result: CallResult | "", signal?: AbortSignal) =>
      api.request<LiaisonCall[]>(`${L}/calls`, {
        query: { result: result || undefined },
        signal,
      }),
    liaisonHistory: (level: number | "", signal?: AbortSignal) =>
      api.request<HistoryRow[]>(`${L}/history`, {
        query: { level: level || undefined },
        signal,
      }),
    liaisonAgreement: (bodyId: string, signal?: AbortSignal) =>
      api.request<Agreement>(`${L}/bodies/${enc(bodyId)}/agreement`, {
        signal,
      }),
    liaisonPutAgreement: (bodyId: string, body: AgreementIn) =>
      api.request<Agreement>(`${L}/bodies/${enc(bodyId)}/agreement`, {
        method: "PUT",
        body,
      }),
    liaisonNewKey: (bodyId: string) =>
      api.request<AgreementKey>(`${L}/bodies/${enc(bodyId)}/agreement/key`, {
        method: "POST",
      }),
    liaisonTestLink: (bodyId: string) =>
      api.request<Agreement>(`${L}/bodies/${enc(bodyId)}/agreement/test`, {
        method: "POST",
      }),
    liaisonShareOffer: (
      incidentId: string,
      partyId: string,
      signal?: AbortSignal,
    ) =>
      api.request<ShareOffer>(
        `${L}/incidents/${enc(incidentId)}/parties/${enc(partyId)}/share`,
        { signal },
      ),
    liaisonShare: (incidentId: string, partyId: string, body: ShareIn) =>
      api.request<Share>(
        `${L}/incidents/${enc(incidentId)}/parties/${enc(partyId)}/share`,
        { method: "POST", body },
      ),
    liaisonShareUpdate: (incidentId: string, partyId: string) =>
      api.request<Share>(
        `${L}/incidents/${enc(incidentId)}/parties/${enc(partyId)}/share/update`,
        { method: "POST" },
      ),
    liaisonHandOver: (incidentId: string, partyId: string, what: HandoverWhat) =>
      api.request<Share>(
        `${L}/incidents/${enc(incidentId)}/parties/${enc(partyId)}/share/handover`,
        { method: "POST", body: { what } },
      ),
    liaisonMessage: (incidentId: string, partyId: string, text: string) =>
      api.request<Share>(
        `${L}/incidents/${enc(incidentId)}/parties/${enc(partyId)}/messages`,
        { method: "POST", body: { text } },
      ),
    liaisonInbox: (state: InboundState | "", q: string, signal?: AbortSignal) =>
      api.request<Inbound[]>(`${L}/inbox`, {
        query: { state: state || undefined, q: q.trim() || undefined },
        signal,
      }),
    liaisonInboxCreate: (id: string, category: string | null) =>
      api.request<Inbound>(`${L}/inbox/${enc(id)}/create`, {
        method: "POST",
        body: { category },
      }),
    liaisonInboxLink: (id: string, incidentId: string) =>
      api.request<Inbound>(`${L}/inbox/${enc(id)}/link`, {
        method: "POST",
        body: { incident_id: incidentId },
      }),
    liaisonInboxDecline: (id: string, reason: string) =>
      api.request<Inbound>(`${L}/inbox/${enc(id)}/decline`, {
        method: "POST",
        body: { reason },
      }),
    liaisonInboxSim: (body: SimOffer) =>
      api.request<Inbound>(`${L}/inbox/sim`, { method: "POST", body }),
    liaisonExchange: (filter: ExchangeFilter, signal?: AbortSignal) =>
      api.request<ExchangeRow[]>(`${L}/exchange`, {
        query: {
          direction: filter.direction || undefined,
          delivery: filter.delivery || undefined,
          days: filter.days,
        },
        signal,
      }),
    liaisonExchangeDetail: (id: string, signal?: AbortSignal) =>
      api.request<ExchangeDetail>(`${L}/exchange/${enc(id)}`, { signal }),
  };
}
