// covers: OS16 (additions/40-staff-training): the library by axis, the update held until published, the quiz paused
// below three usable questions, the phones' sync, and the one change feed reloading the training page.
import { QueryClient } from "@tanstack/react-query";
import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { applySyncItems } from "../lib/sync";
import { branchCounts, topicTree, type LessonRow, type Meta, type SyncStatus, type Topic } from "../lib/training";
import { fakeApi, fakeAuth, OPERATOR_CLAIMS, renderApp } from "../test/render";
import { TrainingPage } from "./TrainingPage";

const OFFICER = { ...OPERATOR_CLAIMS, realm_access: { roles: ["personnel_officer"] } };

const META: Meta = {
  kinds: [],
  setting: {
    assign_days: 60,
    remind_days: 30,
    alert_days: 15,
    pass_pct: 80,
    max_attempts: 3,
    quiz_size: 5,
    validity_months: 24,
    campaign_repeat: 3,
    updated_by_name: null,
    updated_at: "2026-11-18T08:00:00Z",
  },
  skills: [],
  units: [],
  can: {
    edit: true,
    bank: true,
    upload: true,
    visibility: true,
    campaign: true,
    ai_questions: false,
    settings: false,
    assign: true,
    slots: true,
    suggestions: true,
    topics: true,
    national: true,
  },
  ai_available: false,
  tus_target: "training_media",
};

function topic(id: string, name: string, parent: string | null, counts: Partial<Topic> = {}): Topic {
  return {
    id,
    key: null,
    gouvernorat_code: null,
    parent_id: parent,
    name_ar: name,
    name_fr: name,
    name_en: name,
    summary: null,
    skill_keys: [],
    sort: 0,
    depth: parent ? 2 : 1,
    visibility: "shown",
    visibility_reason: null,
    lessons: 0,
    questions: 0,
    videos: 0,
    pdfs: 0,
    updated_at: "2026-11-18T08:00:00Z",
    ...counts,
  };
}

const TOPICS = [
  topic("t-aid", "Secourisme", null, { lessons: 1 }),
  topic("t-bleed", "Hémorragies", "t-aid", { lessons: 1, questions: 3, pdfs: 1 }),
];

function lesson(overrides: Partial<LessonRow> = {}): LessonRow {
  return {
    id: "l-1",
    title: "[SIM] Arrêter une hémorragie",
    skill_keys: [],
    kind_keys: [],
    topic_ids: ["t-bleed"],
    minutes: 8,
    state: "published",
    visibility: "shown",
    gouvernorat_code: null,
    questions: 3,
    pending_questions: 0,
    media: 1,
    done: 4,
    has_update: true,
    usable_questions: 2,
    quiz_short: true,
    updated_at: "2026-11-18T08:00:00Z",
    ...overrides,
  };
}

describe("Training", () => {
  it("adds up a branch of axes", () => {
    const tree = topicTree(TOPICS);
    const byId = new Map(TOPICS.map((x) => [x.id, x]));
    expect(branchCounts(tree, byId, "t-aid")).toMatchObject({ lessons: 2, questions: 3, pdfs: 1 });
  });

  it("files the lessons under their axis and says what waits for publishing", async () => {
    const trainingLessons = vi.fn(() => Promise.resolve([lesson()]));
    const api = fakeApi({
      trainingMeta: vi.fn(() => Promise.resolve(META)),
      trainingTopics: vi.fn(() => Promise.resolve(TOPICS)),
      trainingLessons,
    });
    renderApp(<TrainingPage tab="library" />, { api, auth: fakeAuth(OFFICER), lang: "fr" });
    const tree = await screen.findByRole("complementary", { name: "Axes" });
    fireEvent.click(await within(tree).findByRole("button", { name: /Hémorragies/ }));
    await waitFor(() => expect(trainingLessons).toHaveBeenLastCalledWith("t-bleed", expect.anything()));
    const row = (await screen.findByRole("button", { name: "[SIM] Arrêter une hémorragie" })).closest("tr");
    if (!row) throw new Error("no row");
    expect(within(row).getByText("Mise à jour en attente")).toBeInTheDocument();
    expect(within(row).getByText(/Quiz suspendu/)).toBeInTheDocument();
    expect(within(row).getByText("2/3")).toBeInTheDocument();
  });

  it("shows the phones' sync and what is held", async () => {
    const sync: SyncStatus = {
      revision: 12,
      held_lessons: 1,
      held_questions: 2,
      held_media: 0,
      short_lessons: 1,
      devices: 5,
      devices_current: 4,
      devices_behind: 1,
      devices_never: 0,
      last_sync: null,
    };
    const api = fakeApi({
      trainingMeta: vi.fn(() => Promise.resolve(META)),
      trainingSync: vi.fn(() => Promise.resolve(sync)),
    });
    renderApp(<TrainingPage tab="sync" />, { api, auth: fakeAuth(OFFICER), lang: "fr" });
    expect(await screen.findByText("4/5")).toBeInTheDocument();
    expect(screen.getByText("2 questions")).toBeInTheDocument();
    expect(screen.getByText("1 leçons au quiz suspendu")).toBeInTheDocument();
  });

  it("reloads on the one change feed", () => {
    const qc = new QueryClient();
    const spy = vi.spyOn(qc, "invalidateQueries");
    applySyncItems(qc, [
      {
        source: "journal",
        seq: 1,
        kind: "training_question",
        id: "q-1",
        op: "U",
        layer: null,
        gouvernorat_code: null,
        at: "2026-11-18T08:00:00Z",
        by: null,
        fields: [],
      },
    ]);
    expect(spy).toHaveBeenCalledWith({ queryKey: ["training"] });
  });
});
