// covers: self-audit on duplication, item 6 (Yamen 2026-12-05): one register of the lessons learned and
// recommendations of every source (crisis axis, securing, register document, inspection, virtual exercise), each
// deposited into the national memory.
import type { ApiClient } from "./api";
import { fetchExport, type ExportFormat } from "./exports";
import type { Download } from "./layersApi";

const S = "/api/v1/staff/memory/lessons";

export const LESSON_SOURCES = ["axis", "securing", "register", "inspection", "exercise", "incident"] as const;
export type LessonSource = (typeof LESSON_SOURCES)[number];
export type LessonState = "standing" | "all";

export interface LessonEntry {
  id: string;
  source: LessonSource;
  parent_id: string;
  parent_label: string;
  kind: "lesson" | "recommendation";
  text: string;
  owner: string | null;
  due_on: string | null;
  status: "open" | "in_progress" | "done" | "dropped" | null;
  proof: string | null;
  overdue: boolean;
  gouvernorat_code: number | null;
  at: string;
  deposited_at: string | null;
  memory_id: string | null;
}

export interface LessonQuery {
  source: LessonSource | "";
  state: LessonState;
  q: string;
}

export const lessonKeys = {
  all: ["memory", "lessons"] as const,
  list: (query: LessonQuery) => ["memory", "lessons", query] as const,
};

const params = (query: LessonQuery) => ({ source: query.source || undefined, state: query.state, q: query.q || undefined });

export function lessonsApi(api: ApiClient) {
  return {
    lessons: (query: LessonQuery, signal?: AbortSignal) =>
      api.request<LessonEntry[]>(S, { signal, query: params(query) }),
    exportLessons: (format: ExportFormat, query: LessonQuery): Promise<Download> =>
      fetchExport(api, `${S}/export`, format, "lessons-register", { query: params(query) }),
    depositLessons: (source: LessonSource, parentId: string) =>
      api.request<{ memory_id: string; deposited: number }>(`${S}/deposit`, {
        method: "POST",
        body: { source, parent_id: parentId },
      }),
  };
}
