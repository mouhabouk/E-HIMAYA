import { vi } from "vitest";
import type {
  ArchiveOverview,
  LearningLabelIn,
  LearningTask,
  learningApi,
  LearningLabel,
  LearningOverview,
  TaskOverview,
  TrainingJob,
} from "../lib/learning";

const OFF = { enabled: false, every_days: 7 };

export const CATEGORY_JOB: TrainingJob = {
  id: "job-1",
  task: "report_category",
  trigger: "manual",
  state: "done",
  requested_by_name: "Yamen Admin",
  requested_at: "2026-10-29T08:00:00Z",
  started_at: "2026-10-29T08:01:00Z",
  finished_at: "2026-10-29T08:02:00Z",
  result: {
    synced: 12,
    promoted: true,
    version: 2,
    primary: 0.87,
    train: 96,
    train_confirmed: 10,
    heldout: 24,
    heldout_confirmed: 4,
  },
  error: null,
};

export const WORDS_JOB: TrainingJob = {
  ...CATEGORY_JOB,
  id: "job-2",
  task: "derja_words",
  trigger: "schedule",
  requested_by_name: "system",
  result: {
    texts: 120,
    count: 1,
    candidates: [
      { word: "ta7rig", count: 7, script: "latn", category: "fire" },
    ],
  },
};

function task(
  key: TaskOverview["task"],
  extra: Partial<TaskOverview> = {},
): TaskOverview {
  return {
    task: key,
    runner: key === "fire_smoke" || key === "victims" ? "trainer" : "worker",
    primary_metric:
      key === "fire_smoke" || key === "victims" ? "map50" : "macro_f1",
    schedule: OFF,
    last_job: null,
    current: null,
    ...extra,
  };
}

export const OVERVIEW: LearningOverview = {
  samples: {
    total: 120,
    by_origin: { weak: 110, operator: 10 },
    by_split: { train: 96, heldout: 24 },
  },
  tasks: [
    task("report_category", {
      last_job: CATEGORY_JOB,
      current: {
        version: 2,
        algorithm: "char-ngram-logreg-v1",
        metrics: {
          model: { n: 24, accuracy: 0.9, macro_f1: 0.87, classes: {} },
          evaluated_on: "all",
        },
        primary_metric: "macro_f1",
        train_samples: 96,
        heldout_samples: 24,
        trained_by_name: "Yamen Admin",
        trained_at: "2026-10-29T08:02:00Z",
      },
    }),
    task("report_lives"),
    task("report_rejected"),
    task("derja_words", {
      last_job: WORDS_JOB,
      schedule: { enabled: true, every_days: 7 },
    }),
    task("fire_smoke"),
    task("victims"),
    task("command_ranker", {
      primary_metric: "top1",
      last_job: {
        ...CATEGORY_JOB,
        id: "job-3",
        task: "command_ranker",
        result: {
          outcomes_linked: 40,
          promoted: true,
          version: 1,
          primary: 0.82,
          rules_top1: 0.55,
          ranked_incidents: 22,
          train: 160,
          heldout: 40,
        },
      },
      current: {
        version: 1,
        algorithm: "logreg",
        metrics: {
          model: { n: 40, accuracy: 0.85, macro_f1: 0.84, classes: {} },
          ranking: {
            incidents: 22,
            top1: 0.82,
            rules_top1: 0.55,
            current_top1: null,
          },
        },
        primary_metric: "top1",
        train_samples: 160,
        heldout_samples: 40,
        trained_by_name: "Yamen Admin",
        trained_at: "2026-10-29T08:02:00Z",
      },
    }),
  ],
};

export const LABEL: LearningLabel = {
  category: "fire",
  lives_at_risk: null,
  rejected: true,
  confirmed: [],
};

const EMPTY_TOTALS = {
  interventions: 0,
  images: 0,
  videos: 0,
  sampled: 0,
  sampled_train: 0,
  sampled_heldout: 0,
  sampled_interventions: 0,
};

/** The trial space [SIM]: three interventions of a made-up archive, a sample drawn for the fire training. */
export const ARCHIVE: ArchiveOverview = {
  batches: [
    {
      id: "b-1",
      task: "fire_smoke",
      media_kind: "image",
      intervention: "حريق غابة عين دراهم",
      occurred_on: "2024-07-22",
      gouvernorat_code: 32,
      consent_ref: "مراسلة 114/2026",
      frame_every_s: null,
      simulated: true,
      side: "train",
      items: 240,
      bytes: 812_000_000,
      sampled: 50,
      created_by_name: "Yamen Admin",
      created_at: "2026-11-16T08:00:00Z",
    },
    {
      id: "b-2",
      task: "fire_smoke",
      media_kind: "video",
      intervention: "حريق مستودع المنطقة الصناعية بن عروس",
      occurred_on: "2025-03-04",
      gouvernorat_code: 13,
      consent_ref: "مراسلة 114/2026",
      frame_every_s: 2,
      simulated: true,
      side: "heldout",
      items: 6,
      bytes: 1_400_000_000,
      sampled: 6,
      created_by_name: "Yamen Admin",
      created_at: "2026-11-16T08:10:00Z",
    },
    {
      id: "b-3",
      task: "victims",
      media_kind: "image",
      intervention: "انهيار بناية سوسة المدينة",
      occurred_on: "2025-01-12",
      gouvernorat_code: 51,
      consent_ref: "مراسلة 114/2026",
      frame_every_s: null,
      simulated: true,
      side: "train",
      items: 85,
      bytes: 290_000_000,
      sampled: 0,
      created_by_name: "Yamen Admin",
      created_at: "2026-11-16T08:20:00Z",
    },
  ],
  totals: {
    fire_smoke: {
      interventions: 2,
      images: 240,
      videos: 6,
      sampled: 56,
      sampled_train: 50,
      sampled_heldout: 6,
      sampled_interventions: 2,
    },
    victims: { ...EMPTY_TOTALS, interventions: 1, images: 85 },
  },
  limits: {
    types: {
      image: ["image/jpeg", "image/png", "image/webp"],
      video: ["video/3gpp", "video/mp4", "video/quicktime", "video/webm"],
    },
    max_bytes: { image: 26_214_400, video: 314_572_800 },
    sample_max: 5000,
    per_intervention_max: 500,
  },
};

export function fakeLearningApi(
  overview: LearningOverview = OVERVIEW,
): ReturnType<typeof learningApi> {
  return {
    learning: vi.fn(() => Promise.resolve(overview)),
    learningJobs: vi.fn(() => Promise.resolve([CATEGORY_JOB, WORDS_JOB])),
    launchTraining: vi.fn((t: LearningTask) =>
      Promise.resolve({ id: "job-9", task: t, state: "queued" as const }),
    ),
    learningDataset: vi.fn(() =>
      Promise.resolve({
        blob: new Blob(["id,text\n"]),
        filename: "e-himaya-report-texts.csv",
      }),
    ),
    archive: vi.fn(() => Promise.resolve(ARCHIVE)),
    createArchiveBatch: vi.fn(() =>
      Promise.resolve({ id: "b-9", side: "train" as const }),
    ),
    uploadArchiveFile: vi.fn(() =>
      Promise.resolve({ status: "added" as const, id: "i-1" }),
    ),
    deleteArchiveBatch: vi.fn(() => Promise.resolve(undefined)),
    drawArchiveSample: vi.fn((body: { task: "fire_smoke" | "victims" }) =>
      Promise.resolve({
        task: body.task,
        added: 40,
        sampled: 40,
        available: 85,
      }),
    ),
    resetArchiveSample: vi.fn((task: "fire_smoke" | "victims") =>
      Promise.resolve({ task, cleared: 56 }),
    ),
    archiveManifest: vi.fn(() =>
      Promise.resolve({
        blob: new Blob(["{}"]),
        filename: "archive-fire-smoke-sample.json",
      }),
    ),
    learningLabel: vi.fn(() => Promise.resolve(LABEL)),
    saveLearningLabel: vi.fn((_id: string, body: LearningLabelIn) =>
      Promise.resolve({
        ...LABEL,
        ...body,
        confirmed: Object.keys(body).sort(),
      }),
    ),
  };
}
