// covers: OS25, the life of a report («حياة البلاغ», Yamen 2026-11-19): the stages of an intervention the server reads
// from the times the platform already keeps (services/api/app/modules/life). One source for the incident page, the
// incidents list and the large screen; the screens only turn the stages into labelled steps of the shared StageTrack.
import type { TFunction } from "i18next";
import type { Stage } from "../components/StageTrack";
import type { ApiClient } from "./api";
import { fetchExport, type ExportFormat } from "./exports";
import type { Download } from "./layersApi";

export type LifeState = "done" | "current" | "todo" | "skipped" | "failed";

export interface LifeStep {
  key: string;
  state: LifeState;
  at?: string | null;
  /** For the current stage: since when it is awaited. */
  since?: string | null;
  /** Minutes after which the awaited stage is late. */
  late_after_min?: number | null;
  /** A reason code (skipped step, cancelled order, call result) or a short value (the promised arrival). */
  note?: string | null;
  /** Who gave the time: app, sms, room. */
  source?: string | null;
}

export interface LifeLine {
  incident_id: string;
  status: string;
  stage: string | null;
  closed: boolean;
  steps: LifeStep[];
}

export interface UnitLine {
  assignment_id: string;
  kind: "resource" | "volunteer";
  label: string | null;
  resource_kind: string | null;
  unit_name: string | null;
  status: string;
  steps: LifeStep[];
}

export interface PartnerLine {
  party_id: string;
  body_name: string;
  official_role: string | null;
  steps: LifeStep[];
}

export interface IncidentLife extends LifeLine {
  units: UnitLine[];
  /** Null when the informed bodies are hidden from this account. */
  partners: PartnerLine[] | null;
}

const L = "/api/v1/staff/life";
const enc = encodeURIComponent;

export const lifeKeys = {
  all: ["life"] as const,
  incident: (id: string) => ["life", "incident", id] as const,
  lines: (ids: readonly string[]) => ["life", "lines", ids.join(",")] as const,
};

export function lifeApi(api: ApiClient) {
  return {
    incidentLife: (id: string, signal?: AbortSignal) => api.request<IncidentLife>(`${L}/incidents/${enc(id)}`, { signal }),
    lifeLines: (ids: readonly string[], signal?: AbortSignal) =>
      api.request<LifeLine[]>(`${L}/incidents`, { signal, query: { ids: ids.join(",") } }),
    exportLife: (id: string, format: ExportFormat): Promise<Download> =>
      fetchExport(api, `${L}/incidents/${enc(id)}/export`, format, `report-life-${id.slice(0, 8)}`),
  };
}

/** Minutes between two times (or until now). */
export function minutesBetween(from: string, to: string | number): number {
  const end = typeof to === "number" ? to : Date.parse(to);
  return Math.max(0, Math.floor((end - Date.parse(from)) / 60_000));
}

/** A current stage waiting longer than its limit. */
export function isLate(step: LifeStep, now: number): boolean {
  return (
    step.state === "current" && !!step.since && step.late_after_min != null && minutesBetween(step.since, now) > step.late_after_min
  );
}

function noteText(t: TFunction, step: LifeStep): string | null {
  if (!step.note) return null;
  const key = `life.note.${step.note}`;
  const known = t(key, { defaultValue: "" });
  return known || step.note;
}

/** The server's stages as the shared track's steps: a label, the time, and the line under it. */
export function toStages(
  steps: readonly LifeStep[],
  t: TFunction,
  now: number,
  { line = "report" }: { line?: "report" | "unit" | "partner" } = {},
): Stage[] {
  return steps.map((s) => {
    const late = isLate(s, now);
    let sub: string | null;
    if (s.state === "current") {
      sub = s.since ? t(late ? "life.lateFor" : "life.waitingFor", { minutes: minutesBetween(s.since, now) }) : t("life.next");
    } else if (s.state === "done") {
      sub = [noteText(t, s), s.source ? t(`life.source.${s.source}`) : null].filter(Boolean).join(" · ") || null;
      if (!sub && line === "report") sub = t(`life.origin.${s.key}`, { defaultValue: "" }) || null;
    } else {
      sub = noteText(t, s);
    }
    return { key: s.key, label: t(`life.step.${s.key}`), at: s.at ?? null, sub, state: s.state, late };
  });
}

/** The durations the room asks for, from the report's own stages (minutes, null when not reached). */
export function durations(steps: readonly LifeStep[], now: number) {
  const at = (k: string) => steps.find((s) => s.key === k && s.state === "done")?.at ?? null;
  const span = (a: string | null, b: string | null) => (a && b ? minutesBetween(a, b) : null);
  const received = at("received");
  const closed = at("closed");
  return {
    toDispatch: span(received, at("dispatched")),
    response: span(received, at("on_scene")),
    toControl: span(at("on_scene"), at("controlled")),
    total: received ? minutesBetween(received, closed ?? now) : null,
  };
}
