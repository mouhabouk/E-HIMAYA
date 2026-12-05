// covers: self-audit on duplication, item 8 (Yamen 2026-12-05): one queue of the account requests of every flow
// (doctors, volunteers, health institutions' accounts, partner bodies' members, institutions), sorted by type, on the
// system administrator's mother board. Each flow keeps its decision; each row opens its screen.
import type { ApiClient } from "./api";
import { fetchExport, type ExportFormat } from "./exports";
import type { Download } from "./layersApi";

const S = "/api/v1/staff/admin-board/account-requests";

export const ACCOUNT_REQUEST_KINDS = ["doctor", "volunteer", "hospital", "body_member", "institution"] as const;
export type AccountRequestKind = (typeof ACCOUNT_REQUEST_KINDS)[number];

export interface AccountRequestEntry {
  kind: AccountRequestKind;
  id: string;
  name: string;
  detail: string | null;
  gouvernorat_code: number | null;
  submitted_at: string;
  /** The dashboard screen where the request's flow decides. */
  link: string;
}

export interface AccountRequestQueue {
  items: AccountRequestEntry[];
  counts: { kind: AccountRequestKind; count: number }[];
}

export interface AccountRequestQuery {
  kind: AccountRequestKind | "";
  q: string;
}

export const accountRequestKeys = {
  all: ["account-requests"] as const,
  list: (query: AccountRequestQuery) => ["account-requests", query] as const,
};

const params = (query: AccountRequestQuery) => ({ kind: query.kind || undefined, q: query.q || undefined });

export function accountRequestsApi(api: ApiClient) {
  return {
    accountRequests: (query: AccountRequestQuery, signal?: AbortSignal) =>
      api.request<AccountRequestQueue>(S, { signal, query: params(query) }),
    exportAccountRequests: (format: ExportFormat, query: AccountRequestQuery): Promise<Download> =>
      fetchExport(api, `${S}/export`, format, "account-requests", { query: params(query) }),
  };
}
