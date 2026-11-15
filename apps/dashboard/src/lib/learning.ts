import type { ApiClient } from "./api";
import type { Download } from "./layersApi";
import type { Category } from "./types";

/**
 * The training centre (docs/learning.md): the system administrator chooses which trainings run, launches them or
 * schedules them (setting `learning.schedule`), and reads their results. The report texts, anonymised, are the data
 * set; the operator confirms the reading of a closed or rejected report, which weighs more than the system's own.
 */

export const LEARNING_TASKS = [
  "report_category",
  "report_lives",
  "report_rejected",
  "derja_words",
  "fire_smoke",
  "victims",
  "command_ranker",
] as const;
export type LearningTask = (typeof LEARNING_TASKS)[number];
/** What the training centre exports: the report texts (CSV) or the image list of a detector (JSON). */
export type LearningDataset = "reports" | "fire_smoke" | "victims";
export type JobState =
  | "queued"
  | "running"
  | "done"
  | "skipped"
  | "failed"
  | "waiting_trainer";
export const LEARNING_SCHEDULE = "learning.schedule";

export interface ScheduleEntry {
  enabled: boolean;
  every_days: number;
}

export type LearningSchedule = Record<LearningTask, ScheduleEntry>;

export interface ClassScores {
  precision: number;
  recall: number;
  f1: number;
  support: number;
}

export interface Scores {
  n: number;
  accuracy: number;
  macro_f1: number;
  classes: Record<string, ClassScores>;
}

export interface WordCandidate {
  word: string;
  count: number;
  script: "ar" | "latn";
  category: string;
}

/** What a job says it did; the keys depend on the task. */
export interface JobResult {
  synced?: number;
  skipped?: string;
  promoted?: boolean;
  version?: number;
  primary?: number;
  train?: number;
  heldout?: number;
  train_confirmed?: number;
  heldout_confirmed?: number;
  evaluated_on?: "confirmed" | "all";
  texts?: number;
  count?: number;
  candidates?: WordCandidate[];
  images?: number;
  confirmed?: number;
  boxes?: Record<string, number>;
  trainer?: { model: string; metrics: Record<string, number>; by: string };
  /** The commander's ranking (AI5c): decisions linked to their outcome, and the rules' first proposal adopted. */
  outcomes_linked?: number;
  ranked_incidents?: number;
  rules_top1?: number;
}

/** The learned ranking against the rules' order on the held-out incidents (AI5c). */
export interface Ranking {
  incidents: number;
  top1: number;
  rules_top1: number;
  current_top1: number | null;
}

export interface TrainingJob {
  id: string;
  task: LearningTask;
  trigger: "manual" | "schedule";
  state: JobState;
  requested_by_name: string;
  requested_at: string;
  started_at: string | null;
  finished_at: string | null;
  result: JobResult;
  error: string | null;
}

export interface TrainedModel {
  version: number;
  algorithm: string;
  metrics: {
    model?: Scores;
    current?: Scores | null;
    baseline?: Scores | null;
    evaluated_on?: "confirmed" | "all";
    ranking?: Ranking;
  };
  primary_metric: string;
  train_samples: number;
  heldout_samples: number;
  trained_by_name: string;
  trained_at: string;
}

export interface TaskOverview {
  task: LearningTask;
  runner: "worker" | "trainer";
  primary_metric: string;
  schedule: ScheduleEntry;
  last_job: TrainingJob | null;
  current: TrainedModel | null;
}

export interface LearningOverview {
  samples: {
    total: number;
    by_origin: Record<string, number>;
    by_split: Record<string, number>;
  };
  tasks: TaskOverview[];
}

export interface LearningLabel {
  category: Category | null;
  lives_at_risk: boolean | null;
  rejected: boolean | null;
  confirmed: string[];
}

export type LearningLabelIn = Partial<
  Pick<LearningLabel, "category" | "lives_at_risk" | "rejected">
>;

/**
 * The trial space (Yamen 2026-11-16, docs/learning.md §7): the Office's archive of intervention photos and videos,
 * brought in by intervention for one training, then an even sample across the interventions for the GPU machine.
 * No training starts here, and the images are never shown: counts only.
 */
export const ARCHIVE_TASKS = ["fire_smoke", "victims"] as const;
export type ArchiveTask = (typeof ARCHIVE_TASKS)[number];
export type ArchiveKind = "image" | "video";

export interface ArchiveBatch {
  id: string;
  task: ArchiveTask;
  media_kind: ArchiveKind;
  intervention: string;
  occurred_on: string | null;
  gouvernorat_code: number | null;
  consent_ref: string;
  frame_every_s: 1 | 2 | null;
  simulated: boolean;
  /** The side of the whole intervention: it never straddles training and test. */
  side: "train" | "heldout";
  items: number;
  bytes: number;
  sampled: number;
  created_by_name: string;
  created_at: string;
}

export interface ArchiveTotals {
  interventions: number;
  images: number;
  videos: number;
  sampled: number;
  sampled_train: number;
  sampled_heldout: number;
  sampled_interventions: number;
}

export interface ArchiveOverview {
  batches: ArchiveBatch[];
  totals: Record<ArchiveTask, ArchiveTotals>;
  limits: {
    types: Record<ArchiveKind, string[]>;
    max_bytes: Record<ArchiveKind, number>;
    sample_max: number;
    per_intervention_max: number;
  };
}

export interface ArchiveBatchIn {
  task: ArchiveTask;
  media_kind: ArchiveKind;
  intervention: string;
  consent_ref: string;
  occurred_on?: string | null;
  gouvernorat_code?: number | null;
  frame_every_s?: 1 | 2 | null;
  simulated?: boolean;
}

export interface ArchiveSampleIn {
  task: ArchiveTask;
  size: number;
  per_intervention: number;
}

export const learningKeys = {
  overview: ["learning"] as const,
  archive: ["learning", "archive"] as const,
  jobs: ["learning", "jobs"] as const,
  label: (reportId: string) => ["learning", "label", reportId] as const,
};

const L = "/api/v1/staff/learning";
const enc = encodeURIComponent;

export function learningApi(api: ApiClient) {
  return {
    learning: (signal?: AbortSignal) =>
      api.request<LearningOverview>(L, { signal }),
    learningJobs: (signal?: AbortSignal) =>
      api.request<TrainingJob[]>(`${L}/jobs`, { signal }),
    launchTraining: (task: LearningTask) =>
      api.request<{ id: string; task: LearningTask; state: JobState }>(
        `${L}/jobs`,
        { method: "POST", body: { task } },
      ),
    learningDataset: async (set: LearningDataset): Promise<Download> => {
      const csv = set === "reports";
      const response = await api.requestRaw(`${L}/datasets/${set}`, {
        accept: csv ? "text/csv" : "application/json",
      });
      return {
        blob: await response.blob(),
        filename: csv
          ? "e-himaya-report-texts.csv"
          : "fire-smoke-manifest.json",
      };
    },
    archive: (signal?: AbortSignal) =>
      api.request<ArchiveOverview>(`${L}/archive`, { signal }),
    createArchiveBatch: (body: ArchiveBatchIn) =>
      api.request<{ id: string; side: "train" | "heldout" }>(
        `${L}/archive/batches`,
        { method: "POST", body },
      ),
    uploadArchiveFile: (batchId: string, file: File) =>
      api.request<{ status: "added" | "duplicate"; id: string }>(
        `${L}/archive/batches/${enc(batchId)}/files`,
        { method: "POST", rawBody: file, rawType: file.type },
      ),
    deleteArchiveBatch: (batchId: string) =>
      api.request<undefined>(`${L}/archive/batches/${enc(batchId)}`, {
        method: "DELETE",
      }),
    drawArchiveSample: (body: ArchiveSampleIn) =>
      api.request<{
        task: ArchiveTask;
        added: number;
        sampled: number;
        available: number;
      }>(`${L}/archive/sample`, { method: "POST", body }),
    resetArchiveSample: (task: ArchiveTask) =>
      api.request<{ task: ArchiveTask; cleared: number }>(
        `${L}/archive/sample/${enc(task)}`,
        { method: "DELETE" },
      ),
    archiveManifest: async (task: ArchiveTask): Promise<Download> => {
      const response = await api.requestRaw(
        `${L}/archive/sample/${enc(task)}`,
        {
          accept: "application/json",
        },
      );
      return {
        blob: await response.blob(),
        filename: `archive-${task.replace("_", "-")}-sample.json`,
      };
    },
    learningLabel: (reportId: string, signal?: AbortSignal) =>
      api.request<LearningLabel>(
        `/api/v1/staff/reports/${enc(reportId)}/learning-label`,
        { signal },
      ),
    saveLearningLabel: (reportId: string, body: LearningLabelIn) =>
      api.request<LearningLabel>(
        `/api/v1/staff/reports/${enc(reportId)}/learning-label`,
        { method: "PUT", body },
      ),
  };
}
