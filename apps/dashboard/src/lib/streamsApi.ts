import type { ApiClient } from "./api";
import type { Page } from "./types";
import type {
  StaffStream,
  StaffStreamDetail,
  StreamStatusFilter,
  ViewerGrant,
} from "./streamTypes";

const enc = encodeURIComponent;
const streamPath = (id: string) => `/api/v1/staff/streams/${enc(id)}`;

/** List filters the API understands (§4): status and gouvernorat; the cursor pages through the rest. */
export interface StreamListFilters {
  status: StreamStatusFilter;
  gouvernorat: number | null;
}

/** Recording download: a pre-signed link to open, or the file itself when the API redirected straight to it. */
export type RecordingDownload =
  | { kind: "link"; url: string }
  | { kind: "file"; blob: Blob; url: string };

export interface CameraInput {
  label: string;
  gouvernorat_code: number;
  org_id: string | null;
  /** Who follows an institution's camera: the institution (staged pre-alert) or the Civil Protection (room at once). */
  monitored_by?: "owner" | "room";
  lat?: number | null;
  lon?: number | null;
}

export interface RegisteredSource {
  id: string;
  path: string;
  publish_url_rtsp: string;
  publish_url_rtmp: string;
  publish_token: string;
  /** A camera: the key its bridge signs the camera's own alarms with (docs/guides/camera-bridge.md), shown once. */
  event_key?: string | null;
}

export interface EventKey {
  camera: string;
  key: string;
}

/** Review point 25: what an institution's camera saw, and what became of it. */
export interface Prealert {
  id: string;
  org_id: string;
  org_name: string | null;
  stream_id: string | null;
  source: "camera" | "sensor";
  label: "fire" | "smoke";
  confidence: number;
  simulated: boolean;
  state: "pending" | "cancelled" | "confirmed" | "escalated";
  /** Who is asked: the safety officer (60 s), then the owner (60 s); `room` for a device the Civil Protection follows. */
  stage: "officer" | "owner" | "room";
  raised_at: string;
  deadline_at: string;
  seconds_left: number;
  reason: string | null;
  report_id: string | null;
  has_frame: boolean;
}

/** Early-warning cameras (Yamen 2026-11-14): active licence, trial, not activated, or a Civil Protection device. */
export type CameraLicenseState = "active" | "trial" | "inactive" | "cp";

export interface OrgCamera {
  id: string;
  label: string | null;
  serial_number: string | null;
  origin: "staff" | "org";
  monitored_by: string;
  status: string;
  state: CameraLicenseState;
  until: string | null;
  license_id: string | null;
  bridge_seen_at: string | null;
  created_at: string;
  org_id: string;
  org_name: string;
  gouvernorat_code: number | null;
  lat: number | null;
  lon: number | null;
}

export interface CameraInventory {
  items: OrgCamera[];
  counts: Record<CameraLicenseState, number>;
}

/** One online payment of a request (Yamen 2026-11-15): the provider's state, never the payer's word. */
export interface CameraPayment {
  id: string;
  provider: "sim" | "clictopay" | "konnect";
  amount_millimes: number;
  state: "created" | "paid" | "failed" | "cancelled" | "refund_due" | "refunded";
  checkout_url: string | null;
  created_at: string;
  paid_at: string | null;
}

/**
 * An institution's request: a written letter (reference and date), or the app's electronic form paid online
 * (amount and payment). Each line holds a number of devices, optional serial numbers and months.
 */
export interface CameraRequest {
  id: string;
  org_id: string;
  org_name: string | null;
  gouvernorat_code: number | null;
  channel: "letter" | "online";
  reference: string | null;
  letter_date: string | null;
  lines: { count: number; serials: string[]; months: number }[];
  devices: number;
  /** The request carries the institution's bridge (its first purchase). */
  bridge: boolean;
  amount_millimes: number | null;
  payment: CameraPayment | null;
  note: string | null;
  state: "awaiting_payment" | "pending" | "approved" | "rejected" | "withdrawn" | "cancelled";
  submitted_at: string;
  decided_at: string | null;
  payment_ref: string | null;
  reason: string | null;
}

/** The camera price list (`orgs.camera_prices`): a year for 1, 2… devices, then per extra device (dinars). */
export interface CameraPrices {
  tiers: { devices: number; year_tnd: number }[];
  extra_device_year_tnd: number;
  /** The bridge, paid once with the institution's first purchase (Yamen 2026-11-15). */
  bridge_tnd?: number;
}

/** One payment as the auditor reads it, with the checks made on it. */
export interface PaymentAuditRow {
  id: string;
  created_at: string;
  paid_at: string | null;
  org_id: string;
  org_name: string;
  org_identifier: string;
  gouvernorat_code: number | null;
  gouvernorat_name: string | null;
  request_id: string;
  request_state: CameraRequest["state"];
  devices: number;
  bridge: boolean;
  months: number[];
  provider: CameraPayment["provider"];
  provider_ref: string | null;
  amount_millimes: number;
  state: CameraPayment["state"];
  amount_matches: boolean;
  issued: boolean;
  flags: ("amount_differs" | "paid_not_issued" | "waiting_issuer" | "refund_due" | "simulation")[];
}

export interface PaymentAudit {
  date_from: string;
  date_to: string;
  items: PaymentAuditRow[];
  totals: Record<CameraPayment["state"], { count: number; millimes: number }>;
  flagged: number;
  truncated: boolean;
  prices: CameraPrices;
  prices_updated_by: string | null;
  prices_updated_at: string | null;
  price_changes: { at: string; actor: string; reason: string | null; before: unknown; after: unknown }[];
}

export interface PaymentAuditFilters {
  from: string;
  to: string;
  state: CameraPayment["state"] | "";
}

/** One line of an approved request: its code (last four characters only), devices and months. */
export interface CameraLicense {
  id: string;
  org_id: string;
  org_name: string | null;
  request_id: string;
  reference: string | null;
  serials: string[];
  devices: number;
  months: number;
  code_hint: string;
  code_expires_at: string;
  state: "issued" | "active" | "ended" | "revoked" | "lapsed";
  issued_at: string;
  starts_at: string | null;
  ends_at: string | null;
  revoke_reason: string | null;
}

const licensePath = "/api/v1/staff/camera-licenses";

/** Typed calls for docs/api/phase-6-contract.md §4 (staff streams). */
export function streamsApi(api: ApiClient) {
  return {
    streams: (
      filters: StreamListFilters,
      opts: { cursor?: string | null; signal?: AbortSignal } = {},
    ) =>
      api.request<Page<StaffStream>>("/api/v1/staff/streams", {
        query: {
          status: filters.status,
          gouvernorat: filters.gouvernorat ?? undefined,
          cursor: opts.cursor ?? undefined,
        },
        signal: opts.signal,
      }),

    stream: (id: string, signal?: AbortSignal) =>
      api.request<StaffStreamDetail>(streamPath(id), { signal }),

    /** Viewer token for WHEP/HLS (audited `stream.view`); valid 5 minutes to start, bound to the stream's path. */
    streamViewer: (id: string) =>
      api.request<ViewerGrant>(`${streamPath(id)}/viewer`, { method: "POST" }),

    /** Ends a stream for everyone (operators, ops managers, field commanders; audited). */
    /**
     * Review point 25 (phase D): registers a fixed camera, here one of an institution. The publish token is shown
     * once; a camera that only offers RTSP (Tapo C200 and the like) is relayed by `infra/camera-relay`.
     */
    registerCamera: (body: CameraInput) =>
      api.request<RegisteredSource>("/api/v1/staff/streams", {
        method: "POST",
        body: { source: "camera", ...body },
      }),

    /** The pre-alerts of the institutions in scope, the false alarms included (newest first). */
    prealerts: (gouvernorat: number | null, signal?: AbortSignal) =>
      api.request<Prealert[]>("/api/v1/staff/prealerts", {
        query: { gouvernorat: gouvernorat ?? undefined },
        signal,
      }),

    /** Every institution's camera in scope with its activation state and place (inventory and map layer). */
    cameraInventory: (gouvernorat: number | null, signal?: AbortSignal) =>
      api.request<CameraInventory>(`${licensePath}/cameras`, {
        query: { gouvernorat: gouvernorat ?? undefined },
        signal,
      }),

    /** The written requests (pending by default); `can_issue` when the caller is a role named issuer. */
    cameraRequests: (state: CameraRequest["state"] | "all", gouvernorat: number | null, signal?: AbortSignal) =>
      api.request<{ items: CameraRequest[]; can_issue: boolean }>(`${licensePath}/requests`, {
        query: { state, gouvernorat: gouvernorat ?? undefined },
        signal,
      }),

    /**
     * Approve a paid request: the system generates one code per line and mails them to the institution. A request
     * paid online already holds its receipt (the provider's reference): no number is typed then.
     */
    approveCameraRequest: (id: string, paymentRef: string) =>
      api.request<CameraLicense[]>(`${licensePath}/requests/${enc(id)}/approve`, {
        method: "POST",
        body: paymentRef ? { payment_ref: paymentRef } : {},
      }),

    rejectCameraRequest: (id: string, reason: string) =>
      api.request<CameraRequest>(`${licensePath}/requests/${enc(id)}/reject`, { method: "POST", body: { reason } }),

    cameraLicenses: (gouvernorat: number | null, signal?: AbortSignal) =>
      api.request<{ items: CameraLicense[]; can_issue: boolean }>(licensePath, {
        query: { gouvernorat: gouvernorat ?? undefined },
        signal,
      }),

    /** Withdraw an activation: its devices stop warning at once (audited, the institution is told). */
    revokeCameraLicense: (id: string, reason: string) =>
      api.request<CameraLicense>(`${licensePath}/${enc(id)}/revoke`, { method: "POST", body: { reason } }),

    /** The auditor's panel (roles named in `orgs.payment_auditors`): payments, checks, prices and their changes. */
    paymentAudit: (filters: PaymentAuditFilters, gouvernorat: number | null, signal?: AbortSignal) =>
      api.request<PaymentAudit>(`${licensePath}/payments`, {
        query: {
          date_from: filters.from || undefined,
          date_to: filters.to || undefined,
          state: filters.state || undefined,
          gouvernorat: gouvernorat ?? undefined,
        },
        signal,
      }),

    /** The same panel as an Excel workbook or a PDF (audited `camera_payment.export`). */
    paymentAuditExport: async (
      format: "xlsx" | "pdf",
      filters: PaymentAuditFilters,
      gouvernorat: number | null,
    ): Promise<{ blob: Blob; filename: string }> => {
      const response = await api.requestRaw(`${licensePath}/payments/export`, {
        query: {
          format,
          date_from: filters.from || undefined,
          date_to: filters.to || undefined,
          state: filters.state || undefined,
          gouvernorat: gouvernorat ?? undefined,
        },
        accept: format === "pdf" ? "application/pdf" : "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
      });
      const match = /filename="([^"]+)"/.exec(response.headers.get("Content-Disposition") ?? "");
      return { blob: await response.blob(), filename: match?.[1] ?? `ehimaya-camera-payments.${format}` };
    },

    /** Record that a payment due back was refunded at the provider; the reason holds the refund's reference. */
    markPaymentRefunded: (id: string, reason: string) =>
      api.request<PaymentAuditRow>(`${licensePath}/payments/${enc(id)}/refunded`, { method: "POST", body: { reason } }),

    /** A new signing key for the camera's bridge, shown once; the old one stops working (audited). */
    renewEventKey: (id: string) =>
      api.request<EventKey>(`${streamPath(id)}/event-key`, { method: "POST" }),

    stopStream: (id: string) =>
      api.request<unknown>(`${streamPath(id)}/stop`, { method: "POST" }),

    /**
     * `GET …/recordings/{media_id}` answers `302` to a short-lived pre-signed URL (audited
     * `stream.recording.download`). The browser follows the redirect: the file comes back with its final URL. If
     * the API answers `{"url"}` instead (like the other staff downloads), that link is returned as is.
     */
    recordingDownload: async (
      streamId: string,
      mediaId: string,
    ): Promise<RecordingDownload> => {
      const response = await api.requestRaw(
        `${streamPath(streamId)}/recordings/${enc(mediaId)}`,
        {
          accept: "application/json, video/mp4;q=0.9, */*;q=0.8",
        },
      );
      const type = response.headers.get("Content-Type") ?? "";
      if (type.includes("application/json")) {
        const body = (await response.json()) as { url?: unknown };
        if (typeof body.url === "string")
          return { kind: "link", url: body.url };
      }
      return { kind: "file", blob: await response.blob(), url: response.url };
    },
  };
}

export type StreamsApi = ReturnType<typeof streamsApi>;

export const streamKeys = {
  listsAll: ["streams"] as const,
  list: (filters: StreamListFilters) =>
    ["streams", filters.status, filters.gouvernorat] as const,
  detailAll: ["stream"] as const,
  detail: (id: string) => ["stream", id] as const,
  prealerts: (gouvernorat: number | null) =>
    ["prealerts", gouvernorat] as const,
  cameraLicensesAll: ["camera-licenses"] as const,
  cameraInventory: (gouvernorat: number | null) => ["camera-licenses", "cameras", gouvernorat] as const,
  cameraRequests: (state: string, gouvernorat: number | null) =>
    ["camera-licenses", "requests", state, gouvernorat] as const,
  cameraLicenses: (gouvernorat: number | null) => ["camera-licenses", "licenses", gouvernorat] as const,
  paymentAudit: (filters: PaymentAuditFilters, gouvernorat: number | null) =>
    ["camera-licenses", "payments", filters.from, filters.to, filters.state, gouvernorat] as const,
};
