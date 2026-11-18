import type { ApiClient, QueryValue, RequestOptions } from "./api";
import type { Download } from "./layersApi";

/**
 * The export rule (Yamen 2026-11-18, «قاعدة التصدير»): every table, list or report of the platform is exported as
 * CSV, Excel and PDF, with the same three buttons (`components/ExportButtons`) and the same renderer on the server
 * (`app.core.table_export`). A page whose table comes from an export route asks that route for the format; a page
 * that computes its table in the browser sends it to `POST /exports/table`.
 */
export const EXPORT_FORMATS = ["csv", "xlsx", "pdf"] as const;
export type ExportFormat = (typeof EXPORT_FORMATS)[number];

export const EXPORT_ACCEPT: Record<ExportFormat, string> = {
  csv: "text/csv",
  xlsx: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  pdf: "application/pdf",
};

export type ExportCell = string | number | boolean | null | undefined;

export interface ExportSheet {
  title: string;
  head: string[];
  rows: ExportCell[][];
}

/** A table the screen already shows: the file's stem (`inspections-places`), its title and its sheets. */
export interface ExportTable {
  name: string;
  title: string;
  subtitle?: string;
  sheets: ExportSheet[];
}

/** One sheet: the common case. */
export function oneSheet(name: string, title: string, head: string[], rows: ExportCell[][], subtitle?: string): ExportTable {
  return { name, title, subtitle, sheets: [{ title, head, rows }] };
}

/** The file name the server gave (Content-Disposition), else the fallback. */
export function fileOf(response: Response, fallback: string): string {
  const match = /filename="([^"]+)"/.exec(response.headers.get("Content-Disposition") ?? "");
  return match?.[1] ?? fallback;
}

/** Fetches an export route in the format asked and hands back the file. */
export async function fetchExport(
  api: ApiClient,
  path: string,
  format: ExportFormat,
  fallback: string,
  options: { query?: Record<string, QueryValue>; body?: unknown; method?: RequestOptions["method"]; formatKey?: string } = {},
): Promise<Download> {
  const key = options.formatKey ?? "format";
  const response = await api.requestRaw(path, {
    method: options.method,
    body: options.body,
    query: { ...(options.query ?? {}), [key]: format },
    accept: EXPORT_ACCEPT[format],
  });
  return { blob: await response.blob(), filename: fileOf(response, `${fallback}.${format}`) };
}

export function exportsApi(api: ApiClient) {
  return {
    /** The table of a screen as a file in the format asked (audited `export.table`). */
    exportTable: async (format: ExportFormat, table: ExportTable): Promise<Download> => {
      const body = {
        format,
        name: table.name,
        title: table.title,
        subtitle: table.subtitle ?? "",
        sheets: table.sheets.map((s) => ({
          title: s.title,
          head: s.head,
          rows: s.rows.map((r) => r.map((v) => (v === undefined ? null : v))),
        })),
      };
      const response = await api.requestRaw("/api/v1/staff/exports/table", { method: "POST", body, accept: EXPORT_ACCEPT[format] });
      return { blob: await response.blob(), filename: fileOf(response, `e-himaya-${table.name}.${format}`) };
    },
  };
}
