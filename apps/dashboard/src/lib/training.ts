/**
 * OS16 (additions/40-staff-training): the continuous training, a tab of the personnel management
 * (`/api/v1/staff/training`). The library is a tree of axes; each axis holds lessons (the information library), the
 * bank of questions with their answers, and short videos and PDF files. An update of published content waits until
 * published; a question under update or withdrawn leaves the apps at once.
 */
import type { ApiClient } from "./api";
import type { Download } from "./layersApi";

const T = "/api/v1/staff/training";
const enc = encodeURIComponent;
const XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";

export type Visibility = "shown" | "hidden" | "withdrawn";
export const VISIBILITIES: readonly Visibility[] = ["shown", "hidden", "withdrawn"];
export type Difficulty = "easy" | "medium" | "hard";
export type LessonState = "draft" | "published" | "archived";
export type MediaKind = "video" | "pdf";
export type SheetStatus = "done" | "done_late" | "late" | "in_progress" | "not_started" | "cancelled";
export const SHEET_STATUSES: readonly SheetStatus[] = ["done", "done_late", "late", "in_progress", "not_started", "cancelled"];
export const SOURCE_KINDS = ["incident", "protocol", "season", "ai", "other"] as const;
export type SourceKind = (typeof SOURCE_KINDS)[number];
export const MIN_QUESTIONS = 3;
export const TUS_TARGET = "training_media";

export interface Kind {
  key: string;
  label_ar: string;
  label_fr: string;
  label_en: string;
  assign: "cert" | "campaign" | "induction" | "none";
  active: boolean;
  sort: number;
}

export interface Setting {
  assign_days: number;
  remind_days: number;
  alert_days: number;
  pass_pct: number;
  max_attempts: number;
  quiz_size: number;
  validity_months: number;
  campaign_repeat: number;
  updated_by_name: string | null;
  updated_at: string;
}
export type SettingInput = Omit<Setting, "updated_by_name" | "updated_at">;

export interface Skill {
  key: string;
  name: Record<string, string>;
  levels: number;
}

export interface UnitRef {
  id: string;
  name_ar: string;
  name_fr: string;
  gouvernorat_code: number;
  head_agent_id: string | null;
  head_name: string | null;
}

export interface Can {
  edit: boolean;
  bank: boolean;
  upload: boolean;
  visibility: boolean;
  campaign: boolean;
  ai_questions: boolean;
  settings: boolean;
  assign: boolean;
  slots: boolean;
  suggestions: boolean;
  topics: boolean;
  national: boolean;
}

export interface Meta {
  kinds: Kind[];
  setting: Setting;
  skills: Skill[];
  units: UnitRef[];
  can: Can;
  ai_available: boolean;
  tus_target: string;
}

export interface Topic {
  id: string;
  key: string | null;
  gouvernorat_code: number | null;
  parent_id: string | null;
  name_ar: string;
  name_fr: string | null;
  name_en: string | null;
  summary: string | null;
  skill_keys: string[];
  sort: number;
  depth: number;
  visibility: Visibility;
  visibility_reason: string | null;
  lessons: number;
  questions: number;
  videos: number;
  pdfs: number;
  updated_at: string;
}

export interface TopicInput {
  name_ar: string;
  name_fr?: string | null;
  name_en?: string | null;
  summary?: string | null;
  parent_id: string | null;
  skill_keys?: string[];
  sort?: number;
}

export interface Paragraph {
  title: string;
  body: string;
}

export interface LessonRow {
  id: string;
  title: string;
  skill_keys: string[];
  kind_keys: string[];
  topic_ids: string[];
  minutes: number;
  state: LessonState;
  visibility: Visibility;
  gouvernorat_code: number | null;
  questions: number;
  pending_questions: number;
  media: number;
  done: number;
  has_update: boolean;
  usable_questions: number;
  quiz_short: boolean;
  updated_at: string;
}

export interface Question {
  id: string;
  gouvernorat_code: number | null;
  skill_keys: string[];
  topic_ids: string[];
  text: string;
  options: string[];
  correct: number;
  explanation: string | null;
  ref: Record<string, unknown>;
  tags: string[];
  difficulty: Difficulty;
  origin: "school" | "manual" | "ai";
  review: "pending" | "approved" | "rejected";
  review_reason: string | null;
  reviewed_by_name: string | null;
  active: boolean;
  visibility: Visibility;
  version: number;
  pending: Partial<QuestionInput> | null;
  pending_by_name: string | null;
  pending_at: string | null;
  lessons: number;
  right_pct: number | null;
  answered: number;
  updated_at: string;
}

export interface QuestionInput {
  text: string;
  options: string[];
  correct: number;
  explanation: string | null;
  skill_keys: string[];
  topic_ids: string[];
  tags: string[];
  difficulty: Difficulty;
  lesson_id?: string | null;
}

export interface Media {
  id: string;
  gouvernorat_code: number | null;
  kind: MediaKind;
  title: string;
  skill_keys: string[];
  kind_keys: string[];
  topic_ids: string[];
  source: string | null;
  content_type: string;
  bytes: number;
  mobile_bytes: number | null;
  duration_s: number | null;
  pages: number | null;
  chapters: { at: number; title: string }[];
  version: number;
  replaces_id: string | null;
  state: "uploading" | "verifying" | "processing" | "ready" | "rejected";
  visibility: Visibility;
  visibility_reason: string | null;
  published: boolean;
  created_by_name: string | null;
  created_at: string;
  lessons: number;
}

export interface MediaInput {
  title: string;
  skill_keys: string[];
  kind_keys: string[];
  topic_ids: string[];
  source: string | null;
  chapters: { at: number; title: string }[];
  published: boolean;
  gouvernorat_code: number | null;
}

export interface Lesson {
  id: string;
  gouvernorat_code: number | null;
  title: string;
  summary: string | null;
  skill_keys: string[];
  min_level: number;
  kind_keys: string[];
  topic_ids: string[];
  minutes: number;
  paragraphs: Paragraph[];
  media: Media[];
  pass_pct: number | null;
  quiz_size: number | null;
  max_attempts: number | null;
  validity_months: number | null;
  offline: boolean;
  state: LessonState;
  visibility: Visibility;
  visibility_reason: string | null;
  version: number;
  questions: Question[];
  pending: (Partial<LessonInput> & { question_ids?: string[] }) | null;
  pending_by_name: string | null;
  pending_at: string | null;
  created_by_name: string | null;
  published_at: string | null;
  updated_at: string;
}

export interface LessonInput {
  title: string;
  summary: string | null;
  skill_keys: string[];
  kind_keys: string[];
  topic_ids: string[];
  min_level: number;
  minutes: number;
  paragraphs: Paragraph[];
  media_ids: string[];
  pass_pct: number | null;
  quiz_size: number | null;
  max_attempts: number | null;
  validity_months: number | null;
  offline: boolean;
}

export interface SyncStatus {
  revision: number;
  held_lessons: number;
  held_questions: number;
  held_media: number;
  short_lessons: number;
  devices: number;
  devices_current: number;
  devices_behind: number;
  devices_never: number;
  last_sync: string | null;
}

export interface Campaign {
  id: string;
  gouvernorat_code: number | null;
  title: string;
  source_kind: SourceKind;
  source_ref: string | null;
  incident_id: string | null;
  lesson_ids: string[];
  lesson_titles: string[];
  skill_keys: string[];
  unit_ids: string[];
  target_gouvernorats: number[];
  agents: number;
  due: string;
  state: "active" | "closed";
  assigned: number;
  done: number;
  done_in_time: number;
  pct: number;
  created_by_name: string | null;
  created_at: string;
  closed_at: string | null;
}

export interface CampaignInput {
  title: string;
  source_kind: SourceKind;
  source_ref: string | null;
  lesson_ids: string[];
  skill_keys: string[];
  unit_ids: string[];
  target_gouvernorats: number[];
  due: string;
  suggestion_id?: string | null;
}

export interface CampaignProgress {
  campaign: Campaign;
  units: { unit_id: string | null; unit_name: string | null; gouvernorat_code: number; assigned: number; done: number; pct: number }[];
}

export interface SheetRow {
  assignment_id: string;
  agent_id: string;
  agent_name: string;
  matricule: string;
  rank: string | null;
  unit_id: string | null;
  unit_name: string | null;
  gouvernorat_code: number;
  lesson_id: string;
  lesson_title: string;
  reason: string;
  campaign_title: string | null;
  skill_key: string | null;
  assigned_at: string;
  due: string | null;
  done_at: string | null;
  attempts: number;
  best_pct: number | null;
  status: SheetStatus;
}

export interface Sheet {
  period_from: string;
  period_to: string;
  rows: SheetRow[];
  counts: Partial<Record<SheetStatus, number>>;
  in_time_pct: number | null;
  mean_pct: number | null;
  truncated: boolean;
}

export interface SheetFilters {
  from: string;
  to: string;
  gouvernorat: number | null;
  unit_id: string | null;
  skill: string | null;
  campaign_id: string | null;
  status: SheetStatus | null;
}

export interface Board {
  in_time_pct: number | null;
  late: number;
  open: number;
  certs_soon: number;
  first_try_pct: number | null;
  alerts: {
    agent_id: string;
    agent_name: string;
    unit_name: string | null;
    kind: "late" | "failed" | "cert_soon";
    lesson_title: string | null;
    due: string | null;
    detail: string | null;
  }[];
  units: {
    unit_id: string | null;
    unit_name: string | null;
    gouvernorat_code: number;
    agents: number;
    open: number;
    late: number;
    done: number;
    in_time_pct: number | null;
  }[];
  weak: { question_id: string; text: string; answered: number; right_pct: number }[];
  campaigns: Campaign[];
}

export interface Suggestion {
  id: string;
  gouvernorat_code: number;
  kind: "campaign" | "lesson_needed" | "agent_lesson";
  title: string;
  detail: string | null;
  evidence: Record<string, unknown>;
  agent_id: string | null;
  agent_name: string | null;
  lesson_id: string | null;
  state: "open" | "accepted" | "dismissed";
  reason: string | null;
  decided_by_name: string | null;
  created_at: string;
}

export interface Slot {
  id: string;
  unit_id: string;
  unit_name: string | null;
  gouvernorat_code: number;
  starts_at: string;
  minutes: number;
  lesson_ids: string[];
  lesson_titles: string[];
  note: string | null;
  state: "planned" | "cancelled" | "done";
  cancelled_reason: string | null;
  created_by_name: string | null;
}

export interface AgentTraining {
  agent_id: string;
  agent_name: string;
  unit_name: string | null;
  skills: { skill_key: string; level: number; cert_expires: string | null; days_left: number | null; open_lessons: string[] }[];
  assignments: {
    id: string;
    lesson_id: string;
    lesson_title: string;
    reason: string;
    campaign_title: string | null;
    skill_key: string | null;
    cert_expires: string | null;
    due: string | null;
    state: "open" | "done" | "cancelled";
    status: string;
    attempts: number;
    best_pct: number | null;
    done_at: string | null;
  }[];
  attempts: { id: string; lesson_id: string; lesson_title: string; taken_at: string; score_pct: number; passed: boolean; practice: boolean }[];
}

export const trainingKeys = {
  all: ["training"] as const,
  meta: ["training", "meta"] as const,
  topics: ["training", "topics"] as const,
  lessons: (topic: string | null) => ["training", "lessons", topic] as const,
  lesson: (id: string) => ["training", "lesson", id] as const,
  questions: (f: QuestionFilters) => ["training", "questions", f] as const,
  media: (f: MediaFilters) => ["training", "media", f] as const,
  sync: ["training", "sync"] as const,
  campaigns: ["training", "campaigns"] as const,
  campaign: (id: string) => ["training", "campaign", id] as const,
  board: (g: number | null) => ["training", "board", g] as const,
  sheet: (f: SheetFilters) => ["training", "sheet", f] as const,
  suggestions: (state: string) => ["training", "suggestions", state] as const,
  slots: ["training", "slots"] as const,
  agent: (id: string) => ["training", "agent", id] as const,
};

export interface QuestionFilters {
  topic: string | null;
  review: string | null;
  q: string;
}

export interface MediaFilters {
  topic: string | null;
  kind: MediaKind | null;
}

/** The name of an axis in the language shown (Arabic when it has no other). */
export function topicName(t: Pick<Topic, "name_ar" | "name_fr" | "name_en">, lang: string): string {
  if (lang === "fr" && t.name_fr) return t.name_fr;
  if (lang === "en" && t.name_en) return t.name_en;
  return t.name_ar;
}

/** The axes as a tree: the children of each axis (the roots under ""), in their order. */
export function topicTree(topics: readonly Topic[]): Map<string, Topic[]> {
  const out = new Map<string, Topic[]>();
  for (const t of topics) {
    const k = t.parent_id ?? "";
    out.set(k, [...(out.get(k) ?? []), t]);
  }
  for (const list of out.values()) list.sort((a, b) => a.sort - b.sort || a.name_ar.localeCompare(b.name_ar));
  return out;
}

/** An axis and every axis below it. */
export function branchOf(tree: Map<string, Topic[]>, id: string): Set<string> {
  const out = new Set([id]);
  const walk = (k: string) => {
    for (const c of tree.get(k) ?? []) {
      out.add(c.id);
      walk(c.id);
    }
  };
  walk(id);
  return out;
}

/** The path of an axis from its root ("First aid › Bleeding"). */
export function topicPath(byId: Map<string, Topic>, id: string, lang: string): string {
  const parts: string[] = [];
  let cur = byId.get(id);
  for (let i = 0; cur && i < 5; i++) {
    parts.unshift(topicName(cur, lang));
    cur = cur.parent_id ? byId.get(cur.parent_id) : undefined;
  }
  return parts.join(" › ");
}

/** What an axis and its branch hold, added up. */
export function branchCounts(tree: Map<string, Topic[]>, byId: Map<string, Topic>, id: string) {
  const sum = { lessons: 0, questions: 0, videos: 0, pdfs: 0 };
  for (const k of branchOf(tree, id)) {
    const t = byId.get(k);
    if (!t) continue;
    sum.lessons += t.lessons;
    sum.questions += t.questions;
    sum.videos += t.videos;
    sum.pdfs += t.pdfs;
  }
  return sum;
}

export function lessonInput(l: Lesson): LessonInput {
  const p = l.pending ?? {};
  return {
    title: p.title ?? l.title,
    summary: p.summary !== undefined ? p.summary : l.summary,
    skill_keys: p.skill_keys ?? l.skill_keys,
    kind_keys: p.kind_keys ?? l.kind_keys,
    topic_ids: p.topic_ids ?? l.topic_ids,
    min_level: p.min_level ?? l.min_level,
    minutes: p.minutes ?? l.minutes,
    paragraphs: p.paragraphs ?? l.paragraphs,
    media_ids: p.media_ids ?? l.media.map((m) => m.id),
    pass_pct: p.pass_pct !== undefined ? p.pass_pct : l.pass_pct,
    quiz_size: p.quiz_size !== undefined ? p.quiz_size : l.quiz_size,
    max_attempts: p.max_attempts !== undefined ? p.max_attempts : l.max_attempts,
    validity_months: p.validity_months !== undefined ? p.validity_months : l.validity_months,
    offline: p.offline ?? l.offline,
  };
}

export function questionInput(q: Question): QuestionInput {
  const p = q.pending ?? {};
  return {
    text: p.text ?? q.text,
    options: p.options ?? q.options,
    correct: p.correct ?? q.correct,
    explanation: p.explanation !== undefined ? p.explanation : q.explanation,
    skill_keys: p.skill_keys ?? q.skill_keys,
    topic_ids: p.topic_ids ?? q.topic_ids,
    tags: p.tags ?? q.tags,
    difficulty: p.difficulty ?? q.difficulty,
  };
}

const blank = (v: string | null | undefined) => (v?.trim() ? v.trim() : null);

export function trainingApi(api: ApiClient) {
  const post = <R>(path: string, body?: unknown) => api.request<R>(`${T}${path}`, { method: "POST", body: body ?? {} });
  return {
    trainingMeta: (signal?: AbortSignal) => api.request<Meta>(`${T}/meta`, { signal }),
    trainingSettings: (body: SettingInput) => api.request<Setting>(`${T}/settings`, { method: "PUT", body }),
    trainingTopics: (signal?: AbortSignal) => api.request<Topic[]>(`${T}/topics`, { signal }),
    createTrainingTopic: (body: TopicInput) =>
      post<Topic>("/topics", { ...body, name_ar: body.name_ar.trim(), summary: blank(body.summary) }),
    updateTrainingTopic: (id: string, body: TopicInput) =>
      api.request<Topic>(`${T}/topics/${enc(id)}`, { method: "PATCH", body: { ...body, name_ar: body.name_ar.trim() } }),
    trainingTopicVisibility: (id: string, visibility: Visibility, reason: string) =>
      post<Topic>(`/topics/${enc(id)}/visibility`, { visibility, reason: reason.trim() }),
    deleteTrainingTopic: (id: string) => api.request<undefined>(`${T}/topics/${enc(id)}`, { method: "DELETE" }),

    trainingLessons: (topic: string | null, signal?: AbortSignal) =>
      api.request<LessonRow[]>(`${T}/lessons`, { query: { topic: topic ?? undefined }, signal }),
    trainingLesson: (id: string, signal?: AbortSignal) => api.request<Lesson>(`${T}/lessons/${enc(id)}`, { signal }),
    createTrainingLesson: (body: LessonInput) => post<Lesson>("/lessons", { ...body, summary: blank(body.summary) }),
    updateTrainingLesson: (id: string, body: LessonInput) =>
      api.request<Lesson>(`${T}/lessons/${enc(id)}`, { method: "PATCH", body: { ...body, summary: blank(body.summary) } }),
    setTrainingLessonQuestions: (id: string, questionIds: string[]) =>
      api.request<Lesson>(`${T}/lessons/${enc(id)}/questions`, { method: "PUT", body: { question_ids: questionIds } }),
    publishTrainingLesson: (id: string) => post<Lesson>(`/lessons/${enc(id)}/publish`),
    discardTrainingLessonUpdate: (id: string) => post<Lesson>(`/lessons/${enc(id)}/discard-update`),
    archiveTrainingLesson: (id: string) => post<Lesson>(`/lessons/${enc(id)}/archive`),
    trainingLessonVisibility: (id: string, visibility: Visibility, reason: string) =>
      post<Lesson>(`/lessons/${enc(id)}/visibility`, { visibility, reason: reason.trim() }),
    draftTrainingQuestions: (id: string, count: number) =>
      api.request<{ created: Question[] }>(`${T}/lessons/${enc(id)}/draft-questions`, { method: "POST", query: { count } }),

    trainingQuestions: (f: QuestionFilters, signal?: AbortSignal) =>
      api.request<Question[]>(`${T}/questions`, {
        query: { topic: f.topic ?? undefined, review: f.review ?? undefined, q: f.q.trim() || undefined },
        signal,
      }),
    createTrainingQuestion: (body: QuestionInput) =>
      post<Question>("/questions", { ...body, explanation: blank(body.explanation) }),
    updateTrainingQuestion: (id: string, body: QuestionInput) =>
      api.request<Question>(`${T}/questions/${enc(id)}`, {
        method: "PATCH",
        body: { ...body, explanation: blank(body.explanation) },
      }),
    publishTrainingQuestion: (id: string) => post<Question>(`/questions/${enc(id)}/publish`),
    discardTrainingQuestionUpdate: (id: string) => post<Question>(`/questions/${enc(id)}/discard-update`),
    reviewTrainingQuestion: (id: string, decision: "approve" | "reject", reason: string | null) =>
      post<Question>(`/questions/${enc(id)}/review`, { decision, reason: blank(reason) }),
    trainingQuestionVisibility: (id: string, visibility: Visibility, reason: string) =>
      post<Question>(`/questions/${enc(id)}/visibility`, { visibility, reason: reason.trim() }),
    importTrainingQuestions: (file: Blob, lessonId: string | null) =>
      api.request<{ created: number; skipped: { row: number; reason: string }[] }>(`${T}/questions/import`, {
        method: "POST",
        rawBody: file,
        rawType: XLSX,
        query: { lesson_id: lessonId ?? undefined },
      }),

    trainingMedia: (f: MediaFilters, signal?: AbortSignal) =>
      api.request<Media[]>(`${T}/media`, { query: { topic: f.topic ?? undefined, kind: f.kind ?? undefined }, signal }),
    updateTrainingMedia: (id: string, body: MediaInput) =>
      api.request<Media>(`${T}/media/${enc(id)}`, { method: "PATCH", body: { ...body, source: blank(body.source) } }),
    trainingMediaVisibility: (id: string, visibility: Visibility, reason: string) =>
      post<Media>(`/media/${enc(id)}/visibility`, { visibility, reason: reason.trim() }),
    trainingMediaUrl: (id: string) => api.request<{ url: string; mobile_url: string | null }>(`${T}/media/${enc(id)}/url`),

    trainingSync: (signal?: AbortSignal) => api.request<SyncStatus>(`${T}/sync`, { signal }),

    trainingCampaigns: (signal?: AbortSignal) => api.request<Campaign[]>(`${T}/campaigns`, { signal }),
    trainingCampaign: (id: string, signal?: AbortSignal) =>
      api.request<CampaignProgress>(`${T}/campaigns/${enc(id)}`, { signal }),
    launchTrainingCampaign: (body: CampaignInput) =>
      post<Campaign>("/campaigns", { ...body, source_ref: blank(body.source_ref) }),
    closeTrainingCampaign: (id: string) => post<Campaign>(`/campaigns/${enc(id)}/close`),

    trainingBoard: (gouvernorat: number | null, signal?: AbortSignal) =>
      api.request<Board>(`${T}/board`, { query: { gouvernorat: gouvernorat ?? undefined }, signal }),
    trainingSheet: (f: SheetFilters, signal?: AbortSignal) =>
      api.request<Sheet>(`${T}/results`, { query: sheetQuery(f), signal }),
    trainingSheetXlsx: async (f: SheetFilters): Promise<Download> => {
      const response = await api.requestRaw(`${T}/results.xlsx`, { query: sheetQuery(f), accept: XLSX });
      return { blob: await response.blob(), filename: `training-results-${f.from}-${f.to}.xlsx` };
    },

    trainingSuggestions: (state: string, signal?: AbortSignal) =>
      api.request<Suggestion[]>(`${T}/suggestions`, { query: { state }, signal }),
    decideTrainingSuggestion: (id: string, decision: "accept" | "dismiss", reason: string | null) =>
      post<Suggestion>(`/suggestions/${enc(id)}/decide`, { decision, reason: blank(reason) }),

    trainingSlots: (signal?: AbortSignal) => api.request<Slot[]>(`${T}/slots`, { signal }),
    createTrainingSlot: (body: { unit_id: string; starts_at: string; minutes: number; lesson_ids: string[]; note: string | null }) =>
      post<Slot>("/slots", { ...body, note: blank(body.note) }),
    cancelTrainingSlot: (id: string, reason: string) => post<Slot>(`/slots/${enc(id)}/cancel`, { reason: reason.trim() }),

    agentTraining: (id: string, signal?: AbortSignal) => api.request<AgentTraining>(`${T}/agents/${enc(id)}`, { signal }),
    assignTraining: (agentId: string, lessonId: string, due: string | null) =>
      post<unknown>(`/agents/${enc(agentId)}/assign`, { lesson_id: lessonId, due }),
    cancelTrainingAssignment: (id: string, reason: string) =>
      post<unknown>(`/assignments/${enc(id)}/cancel`, { reason: reason.trim() }),
  };
}

function sheetQuery(f: SheetFilters) {
  return {
    from: f.from,
    to: f.to,
    gouvernorat: f.gouvernorat ?? undefined,
    unit_id: f.unit_id ?? undefined,
    skill: f.skill ?? undefined,
    campaign_id: f.campaign_id ?? undefined,
    status: f.status ?? undefined,
  };
}
