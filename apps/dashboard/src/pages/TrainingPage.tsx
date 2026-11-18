// covers: OS16 (additions/40-staff-training): the continuous training, a tab of the personnel management. The library
// is a tree of axes; each axis holds its lessons (the information library), its questions with their answers and its
// videos and PDF files. The training team feeds and updates it; an update of published content waits for «نشر
// التحيين», and a question under update or withdrawn leaves the apps at once.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useMemo, useRef, useState, type ReactNode, type SyntheticEvent } from "react";
import { useTranslation } from "react-i18next";
import { NavLink, useNavigate } from "react-router";
import { ErrorBox, Loading } from "../components/Feedback";
import { PageTitle } from "../components/PageTitle";
import { Stepper } from "../components/Stepper";
import { config } from "../config";
import { useAuth } from "../context/auth";
import { useServices } from "../context/services";
import { errorMessageKey } from "../lib/api";
import { useCan } from "../lib/features";
import { useDebounced, useFormat, useGouvernorats, useLanguage } from "../lib/hooks";
import { saveDownload } from "../lib/layersApi";
import { canReadPersonnel } from "../lib/roles";
import { sha256Hex } from "../lib/sha256";
import {
  MIN_QUESTIONS,
  SHEET_STATUSES,
  SOURCE_KINDS,
  TUS_TARGET,
  VISIBILITIES,
  branchCounts,
  lessonInput,
  questionInput,
  topicName,
  topicPath,
  topicTree,
  trainingKeys,
  type Can,
  type CampaignInput,
  type Lesson,
  type LessonInput,
  type Media,
  type MediaKind,
  type Meta,
  type Question,
  type QuestionInput,
  type SettingInput,
  type SheetFilters,
  type SheetStatus,
  type SourceKind,
  type Topic,
  type Visibility,
} from "../lib/training";
import { TusUpload } from "../lib/tus";

export type TrainingTab = "library" | "bank" | "media" | "campaigns" | "board" | "results" | "suggestions" | "slots" | "sync";
const SUBTABS: readonly [TrainingTab, string, string][] = [
  ["library", "/personnel/training", "training"],
  ["bank", "/personnel/training/bank", "training.bank"],
  ["media", "/personnel/training/media", "training.media"],
  ["campaigns", "/personnel/training/campaigns", "training.campaigns"],
  ["board", "/personnel/training/board", "training.board"],
  ["results", "/personnel/training/results", "training.results"],
  ["suggestions", "/personnel/training/suggestions", "training.suggestions"],
  ["slots", "/personnel/training/slots", "training.slots"],
  ["sync", "/personnel/training/sync", "training.sync"],
];
const PERSONNEL_TABS: readonly [string, string, string][] = [
  ["agents", "/personnel", "personnel"],
  ["absences", "/personnel/absences", "personnel.absences"],
  ["strength", "/personnel/strength", "personnel.strength"],
];
const MIN_REASON = 3;
type Shelf = "lessons" | "questions" | "media";

function useByRole(): boolean {
  const { user } = useAuth();
  return canReadPersonnel(user?.identity.roles ?? []);
}

function useInvalidate() {
  const qc = useQueryClient();
  return () => void qc.invalidateQueries({ queryKey: trainingKeys.all });
}

/** The day ``days`` from today (ISO), read once when a form opens. */
function dayFrom(days: number): string {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return d.toISOString().slice(0, 10);
}

function useMeta(enabled = true) {
  const { api } = useServices();
  return useQuery({ queryKey: trainingKeys.meta, queryFn: ({ signal }) => api.trainingMeta(signal), enabled });
}

function useTopics() {
  const { api } = useServices();
  const lang = useLanguage();
  const q = useQuery({ queryKey: trainingKeys.topics, queryFn: ({ signal }) => api.trainingTopics(signal) });
  const topics = useMemo(() => q.data ?? [], [q.data]);
  const tree = useMemo(() => topicTree(topics), [topics]);
  const byId = useMemo(() => new Map(topics.map((t) => [t.id, t])), [topics]);
  const pathOf = (id: string) => topicPath(byId, id, lang);
  return { query: q, topics, tree, byId, pathOf, lang };
}

function Field({ id, label, children, wide }: { id: string; label: string; children: ReactNode; wide?: boolean }) {
  return (
    <div className={`field${wide ? " field--wide" : ""}`}>
      <label htmlFor={id}>{label}</label>
      {children}
    </div>
  );
}

function Problem({ error }: { error: unknown }) {
  const { t } = useTranslation();
  if (error === null || error === undefined) return null;
  return (
    <p className="alert alert--error" role="alert">
      {t(errorMessageKey(error))}
    </p>
  );
}

function SimTag({ show }: { show: boolean }) {
  return show ? <span className="tag tag--sim">[SIM]</span> : null;
}

function VisibilityTag({ v }: { v: Visibility }) {
  const { t } = useTranslation();
  if (v === "shown") return null;
  return <span className={`tag training-vis training-vis--${v}`}>{t(`training.visibility.${v}`)}</span>;
}

/** Show, hide or withdraw, with the reason asked in place (audited by the server). */
function VisibilityControl({
  value,
  onChange,
  pending,
}: {
  value: Visibility;
  onChange: (v: Visibility, reason: string) => void;
  pending: boolean;
}) {
  const { t } = useTranslation();
  const id = useId();
  const [target, setTarget] = useState<Visibility | null>(null);
  const [reason, setReason] = useState("");
  if (!target)
    return (
      <span className="training-vis-actions">
        {VISIBILITIES.filter((v) => v !== value).map((v) => (
          <button key={v} type="button" className="btn btn--small btn--ghost" onClick={() => setTarget(v)}>
            {t(`training.visibilityAction.${v}`)}
          </button>
        ))}
      </span>
    );
  return (
    <span className="inline-reason">
      <label htmlFor={id} className="visually-hidden">
        {t("training.reason")}
      </label>
      <input
        id={id}
        value={reason}
        maxLength={500}
        placeholder={t("training.reason")}
        onChange={(e) => setReason(e.target.value)}
      />
      <button
        type="button"
        className="btn btn--small"
        disabled={pending || reason.trim().length < MIN_REASON}
        onClick={() => {
          onChange(target, reason);
          setTarget(null);
          setReason("");
        }}
      >
        {t(`training.visibilityAction.${target}`)}
      </button>
      <button type="button" className="btn btn--small btn--ghost" onClick={() => setTarget(null)}>
        {t("common.cancel")}
      </button>
    </span>
  );
}

/** Several axes picked from the tree (a searchable list of their full paths). */
function TopicPicker({ id, value, onChange }: { id: string; value: string[]; onChange: (v: string[]) => void }) {
  const { t } = useTranslation();
  const { topics, pathOf } = useTopics();
  const options = useMemo(
    () => topics.map((x) => ({ id: x.id, path: pathOf(x.id) })).sort((a, b) => a.path.localeCompare(b.path)),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [topics],
  );
  return (
    <div className="training-picker">
      <ul className="chips" aria-label={t("training.axes")}>
        {value.map((v) => (
          <li key={v} className="chip">
            {pathOf(v)}
            <button
              type="button"
              className="btn btn--small btn--ghost"
              aria-label={t("training.removeAxis", { name: pathOf(v) })}
              onClick={() => onChange(value.filter((x) => x !== v))}
            >
              ×
            </button>
          </li>
        ))}
      </ul>
      <select
        id={id}
        value=""
        onChange={(e) => e.target.value && onChange([...value, e.target.value].slice(0, 8))}
      >
        <option value="">{t("training.addAxis")}</option>
        {options
          .filter((o) => !value.includes(o.id))
          .map((o) => (
            <option key={o.id} value={o.id}>
              {o.path}
            </option>
          ))}
      </select>
    </div>
  );
}

function SkillPicker({ id, meta, value, onChange }: { id: string; meta: Meta; value: string[]; onChange: (v: string[]) => void }) {
  const lang = useLanguage();
  const { t } = useTranslation();
  return (
    <div className="chips" role="group" aria-labelledby={id}>
      {meta.skills.map((s) => {
        const on = value.includes(s.key);
        return (
          <button
            key={s.key}
            type="button"
            className={`chip chip--toggle${on ? " chip--on" : ""}`}
            aria-pressed={on}
            onClick={() => onChange(on ? value.filter((k) => k !== s.key) : [...value, s.key])}
          >
            {s.name[lang] ?? s.name.ar ?? s.key}
          </button>
        );
      })}
      {meta.skills.length === 0 && <span className="muted">{t("training.noSkills")}</span>}
    </div>
  );
}

// ---------------------------------------------------------------- the page

export function TrainingPage({ tab }: { tab: TrainingTab }) {
  const { t } = useTranslation();
  const byRole = useByRole();
  const canAgents = useCan("personnel", byRole);
  const canAbsences = useCan("personnel.absences", byRole);
  const canStrength = useCan("personnel.strength", byRole);
  const shownPersonnel = [canAgents, canAbsences, canStrength];
  const subCan = {
    library: useCan("training", byRole),
    bank: useCan("training.bank", byRole),
    media: useCan("training.media", byRole),
    campaigns: useCan("training.campaigns", byRole),
    board: useCan("training.board", byRole),
    results: useCan("training.results", byRole),
    suggestions: useCan("training.suggestions", byRole),
    slots: useCan("training.slots", byRole),
    sync: useCan("training.sync", byRole),
  } satisfies Record<TrainingTab, boolean>;
  const meta = useMeta();
  return (
    <div className="page personnel-page training-page">
      <div className="page__head">
        <PageTitle print icon="manageAccounts" tone="navy">
          {t("personnel.title")}
        </PageTitle>
      </div>
      <nav className="tabs" aria-label={t("personnel.tabs.label")}>
        {PERSONNEL_TABS.map(([key, to], i) =>
          shownPersonnel[i] ? (
            <NavLink key={key} to={to} end className="tabs__tab">
              {t(`personnel.tabs.${key}`)}
            </NavLink>
          ) : null,
        )}
        <NavLink to="/personnel/training" className="tabs__tab tabs__tab--active" aria-current="page">
          {t("personnel.tabs.training")}
        </NavLink>
      </nav>
      <nav className="tabs tabs--sub" aria-label={t("training.tabsLabel")}>
        {SUBTABS.filter(([key]) => subCan[key]).map(([key, to]) => (
          <NavLink key={key} to={to} end className={({ isActive }) => `tabs__tab${isActive ? " tabs__tab--active" : ""}`}>
            {t(`training.tabs.${key}`)}
          </NavLink>
        ))}
      </nav>
      {meta.isPending && <Loading />}
      {meta.isError && <ErrorBox error={meta.error} onRetry={() => void meta.refetch()} />}
      {meta.data && (
        <>
          {tab === "library" && <LibraryTab meta={meta.data} />}
          {tab === "bank" && <QuestionsShelf meta={meta.data} topic={null} withFilters />}
          {tab === "media" && <MediaShelf meta={meta.data} topic={null} />}
          {tab === "campaigns" && <CampaignsTab meta={meta.data} />}
          {tab === "board" && <BoardTab />}
          {tab === "results" && <ResultsTab meta={meta.data} />}
          {tab === "suggestions" && <SuggestionsTab can={meta.data.can} />}
          {tab === "slots" && <SlotsTab meta={meta.data} />}
          {tab === "sync" && <SyncTab meta={meta.data} />}
        </>
      )}
    </div>
  );
}

// ---------------------------------------------------------------- the library by axis

function LibraryTab({ meta }: { meta: Meta }) {
  const { t } = useTranslation();
  const { query, tree, byId, pathOf, lang } = useTopics();
  const [selected, setSelected] = useState<string | null>(null);
  const [shelf, setShelf] = useState<Shelf>("lessons");
  const current = selected ? byId.get(selected) : undefined;
  return (
    <div className="training-library">
      <aside className="card training-tree" aria-label={t("training.axes")}>
        <h2 className="card__title">{t("training.axes")}</h2>
        {query.isPending && <Loading />}
        {query.isError && <ErrorBox error={query.error} onRetry={() => void query.refetch()} />}
        <button
          type="button"
          className={`training-tree__all${selected === null ? " training-tree__node--on" : ""}`}
          onClick={() => setSelected(null)}
        >
          {t("training.allAxes")}
        </button>
        <TopicBranch tree={tree} byId={byId} parent="" selected={selected} onSelect={setSelected} lang={lang} />
        {meta.can.topics && <TopicForm parent={null} onDone={() => undefined} />}
      </aside>
      <section className="training-axis" aria-live="polite">
        <div className="card training-axis__head">
          <h2>{current ? pathOf(current.id) : t("training.allAxes")}</h2>
          {current && <AxisTools topic={current} can={meta.can} onDeleted={() => setSelected(current.parent_id)} />}
          <div className="segmented" role="tablist" aria-label={t("training.shelves")}>
            {(["lessons", "questions", "media"] as const).map((s) => (
              <button
                key={s}
                type="button"
                role="tab"
                aria-selected={shelf === s}
                className={`segmented__item${shelf === s ? " segmented__item--on" : ""}`}
                onClick={() => setShelf(s)}
              >
                {t(`training.shelf.${s}`)}
                {current && <span className="count"> {shelfCount(tree, byId, current.id, s)}</span>}
              </button>
            ))}
          </div>
        </div>
        {shelf === "lessons" && <LessonsShelf meta={meta} topic={selected} />}
        {shelf === "questions" && <QuestionsShelf meta={meta} topic={selected} />}
        {shelf === "media" && <MediaShelf meta={meta} topic={selected} />}
      </section>
    </div>
  );
}

function shelfCount(tree: Map<string, Topic[]>, byId: Map<string, Topic>, id: string, shelf: Shelf): number {
  const c = branchCounts(tree, byId, id);
  return shelf === "lessons" ? c.lessons : shelf === "questions" ? c.questions : c.videos + c.pdfs;
}

function TopicBranch({
  tree,
  byId,
  parent,
  selected,
  onSelect,
  lang,
}: {
  tree: Map<string, Topic[]>;
  byId: Map<string, Topic>;
  parent: string;
  selected: string | null;
  onSelect: (id: string) => void;
  lang: string;
}) {
  const { t } = useTranslation();
  const children = tree.get(parent) ?? [];
  if (children.length === 0) return null;
  return (
    <ul className="tree">
      {children.map((x) => {
        const c = branchCounts(tree, byId, x.id);
        return (
          <li key={x.id}>
            <button
              type="button"
              className={`training-tree__node${selected === x.id ? " training-tree__node--on" : ""}`}
              aria-current={selected === x.id ? "true" : undefined}
              onClick={() => onSelect(x.id)}
            >
              <span dir="auto">{topicName(x, lang)}</span>
              <span className="cell-sub">
                {t("training.counts", { lessons: c.lessons, questions: c.questions, media: c.videos + c.pdfs })}
              </span>
              <VisibilityTag v={x.visibility} />
            </button>
            <TopicBranch tree={tree} byId={byId} parent={x.id} selected={selected} onSelect={onSelect} lang={lang} />
          </li>
        );
      })}
    </ul>
  );
}

function AxisTools({ topic, can, onDeleted }: { topic: Topic; can: Can; onDeleted: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const invalidate = useInvalidate();
  const [mode, setMode] = useState<"none" | "child" | "edit">("none");
  const visibility = useMutation({
    mutationFn: ({ v, reason }: { v: Visibility; reason: string }) => api.trainingTopicVisibility(topic.id, v, reason),
    onSuccess: invalidate,
  });
  const remove = useMutation({
    mutationFn: () => api.deleteTrainingTopic(topic.id),
    onSuccess: () => {
      invalidate();
      onDeleted();
    },
  });
  if (!can.topics) return topic.summary ? <p className="muted">{topic.summary}</p> : null;
  return (
    <div className="training-axis__tools">
      {topic.summary && <p className="muted">{topic.summary}</p>}
      <SimTag show={topic.key !== null} />
      <VisibilityTag v={topic.visibility} />
      <div className="actions">
        {topic.depth < 3 && (
          <button type="button" className="btn btn--small" onClick={() => setMode("child")}>
            {t("training.addChild")}
          </button>
        )}
        <button type="button" className="btn btn--small btn--ghost" onClick={() => setMode("edit")}>
          {t("training.editAxis")}
        </button>
        <VisibilityControl
          value={topic.visibility}
          pending={visibility.isPending}
          onChange={(v, reason) => visibility.mutate({ v, reason })}
        />
        {topic.lessons + topic.questions + topic.videos + topic.pdfs === 0 && (
          <button type="button" className="btn btn--small btn--ghost" onClick={() => remove.mutate()}>
            {t("training.deleteAxis")}
          </button>
        )}
      </div>
      {topic.visibility !== "shown" && <p className="muted">{t("training.axisHiddenNote")}</p>}
      <Problem error={visibility.error ?? remove.error} />
      {mode === "child" && <TopicForm parent={topic} onDone={() => setMode("none")} open />}
      {mode === "edit" && <TopicForm parent={null} topic={topic} onDone={() => setMode("none")} open />}
    </div>
  );
}

function TopicForm({ parent, topic, onDone, open }: { parent: Topic | null; topic?: Topic; onDone: () => void; open?: boolean }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const invalidate = useInvalidate();
  const ids = { ar: useId(), fr: useId(), en: useId(), summary: useId() };
  const [shown, setShown] = useState(open ?? false);
  const [nameAr, setNameAr] = useState(topic?.name_ar ?? "");
  const [nameFr, setNameFr] = useState(topic?.name_fr ?? "");
  const [nameEn, setNameEn] = useState(topic?.name_en ?? "");
  const [summary, setSummary] = useState(topic?.summary ?? "");
  const save = useMutation({
    mutationFn: () => {
      const body = {
        name_ar: nameAr,
        name_fr: nameFr.trim() || null,
        name_en: nameEn.trim() || null,
        summary,
        parent_id: topic ? topic.parent_id : (parent?.id ?? null),
        skill_keys: topic?.skill_keys ?? parent?.skill_keys ?? [],
        sort: topic?.sort ?? 0,
      };
      return topic ? api.updateTrainingTopic(topic.id, body) : api.createTrainingTopic(body);
    },
    onSuccess: () => {
      invalidate();
      setShown(open ?? false);
      setNameAr("");
      onDone();
    },
  });
  if (!shown)
    return (
      <button type="button" className="btn btn--small btn--primary" onClick={() => setShown(true)}>
        {t("training.addRoot")}
      </button>
    );
  const submit = (e: SyntheticEvent) => {
    e.preventDefault();
    save.mutate();
  };
  return (
    <form className="card training-form" onSubmit={submit} noValidate>
      <h3>{topic ? t("training.editAxis") : parent ? t("training.addChildOf", { name: parent.name_ar }) : t("training.addRoot")}</h3>
      <div className="form-grid">
        <Field id={ids.ar} label={t("training.nameAr")}>
          <input id={ids.ar} dir="rtl" required value={nameAr} maxLength={120} onChange={(e) => setNameAr(e.target.value)} />
        </Field>
        <Field id={ids.fr} label={t("training.nameFr")}>
          <input id={ids.fr} dir="ltr" value={nameFr} maxLength={120} onChange={(e) => setNameFr(e.target.value)} />
        </Field>
        <Field id={ids.en} label={t("training.nameEn")}>
          <input id={ids.en} dir="ltr" value={nameEn} maxLength={120} onChange={(e) => setNameEn(e.target.value)} />
        </Field>
        <Field id={ids.summary} label={t("training.summary")} wide>
          <textarea id={ids.summary} value={summary} maxLength={500} rows={2} onChange={(e) => setSummary(e.target.value)} />
        </Field>
      </div>
      <Problem error={save.error} />
      <div className="actions">
        <button type="submit" className="btn btn--primary" disabled={save.isPending || nameAr.trim().length < 2}>
          {t("aiSettings.save")}
        </button>
        <button
          type="button"
          className="btn"
          onClick={() => {
            setShown(false);
            onDone();
          }}
        >
          {t("common.cancel")}
        </button>
      </div>
    </form>
  );
}

// ---------------------------------------------------------------- lessons (the information library)

function LessonState({ row }: { row: { state: string; has_update: boolean; quiz_short: boolean; visibility: Visibility } }) {
  const { t } = useTranslation();
  return (
    <span className="training-states">
      <span className={`tag training-state training-state--${row.state}`}>{t(`training.lessonState.${row.state}`)}</span>
      {row.has_update && <span className="tag training-held">{t("training.heldUpdate")}</span>}
      {row.quiz_short && <span className="tag training-short">{t("training.quizPaused")}</span>}
      <VisibilityTag v={row.visibility} />
    </span>
  );
}

function LessonsShelf({ meta, topic }: { meta: Meta; topic: string | null }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const { pathOf } = useTopics();
  const [open, setOpen] = useState<string | null>(null);
  const lessons = useQuery({
    queryKey: trainingKeys.lessons(topic),
    queryFn: ({ signal }) => api.trainingLessons(topic, signal),
  });
  return (
    <>
      {meta.can.edit && open === null && (
        <div className="actions">
          <button type="button" className="btn btn--primary" onClick={() => setOpen("new")}>
            {t("training.newLesson")}
          </button>
        </div>
      )}
      {open !== null && (
        <LessonEditor meta={meta} id={open === "new" ? null : open} topic={topic} onClose={() => setOpen(null)} />
      )}
      {lessons.isPending && <Loading />}
      {lessons.isError && <ErrorBox error={lessons.error} onRetry={() => void lessons.refetch()} />}
      {lessons.data?.length === 0 && <p className="card empty">{t("training.noLessons")}</p>}
      {lessons.data && lessons.data.length > 0 && (
        <div className="table-wrap card">
          <table className="table">
            <caption className="visually-hidden">{t("training.shelf.lessons")}</caption>
            <thead>
              <tr>
                <th scope="col">{t("training.col.title")}</th>
                <th scope="col">{t("training.col.axes")}</th>
                <th scope="col">{t("training.col.questions")}</th>
                <th scope="col">{t("training.col.media")}</th>
                <th scope="col">{t("training.col.done")}</th>
                <th scope="col">{t("training.col.state")}</th>
              </tr>
            </thead>
            <tbody>
              {lessons.data.map((l) => (
                <tr key={l.id}>
                  <td dir="auto">
                    <button type="button" className="link-button" onClick={() => setOpen(l.id)}>
                      {l.title}
                    </button>
                    <span className="cell-sub">{t("training.minutes", { n: l.minutes })}</span>
                  </td>
                  <td>{l.topic_ids.map((id) => pathOf(id)).join("، ") || t("training.noAxis")}</td>
                  <td>
                    {l.usable_questions}/{l.questions}
                    {l.pending_questions > 0 && (
                      <span className="cell-sub">{t("training.pendingReview", { n: l.pending_questions })}</span>
                    )}
                  </td>
                  <td>{l.media}</td>
                  <td>{l.done}</td>
                  <td>
                    <LessonState row={l} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}

const EMPTY_LESSON = (topic: string | null): LessonInput => ({
  title: "",
  summary: null,
  skill_keys: [],
  kind_keys: [],
  topic_ids: topic ? [topic] : [],
  min_level: 0,
  minutes: 8,
  paragraphs: [{ title: "", body: "" }],
  media_ids: [],
  pass_pct: null,
  quiz_size: null,
  max_attempts: null,
  validity_months: null,
  offline: true,
});

function LessonEditor({ meta, id, topic, onClose }: { meta: Meta; id: string | null; topic: string | null; onClose: () => void }) {
  const { api } = useServices();
  const lesson = useQuery({
    queryKey: trainingKeys.lesson(id ?? "new"),
    queryFn: ({ signal }) => api.trainingLesson(id ?? "", signal),
    enabled: id !== null,
  });
  if (id !== null && lesson.isPending) return <Loading />;
  if (lesson.isError) return <ErrorBox error={lesson.error} onRetry={() => void lesson.refetch()} />;
  return <LessonForm key={lesson.data?.updated_at ?? "new"} meta={meta} lesson={lesson.data ?? null} topic={topic} onClose={onClose} />;
}

function LessonForm({ meta, lesson, topic, onClose }: { meta: Meta; lesson: Lesson | null; topic: string | null; onClose: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const invalidate = useInvalidate();
  const fmt = useFormat();
  const ids = { title: useId(), summary: useId(), axes: useId(), skills: useId(), minutes: useId(), media: useId() };
  const [form, setForm] = useState<LessonInput>(lesson ? lessonInput(lesson) : EMPTY_LESSON(topic));
  const [questionIds, setQuestionIds] = useState<string[]>(
    lesson?.pending?.question_ids ?? lesson?.questions.map((q) => q.id) ?? [],
  );
  const set = <K extends keyof LessonInput>(k: K, v: LessonInput[K]) => setForm((f) => ({ ...f, [k]: v }));
  const readOnly = !meta.can.edit;
  const published = lesson?.state === "published";
  const done = (l: Lesson) => {
    qc.setQueryData(trainingKeys.lesson(l.id), l);
    invalidate();
  };
  const save = useMutation({
    mutationFn: async () => {
      const saved = lesson ? await api.updateTrainingLesson(lesson.id, form) : await api.createTrainingLesson(form);
      const before = lesson?.pending?.question_ids ?? lesson?.questions.map((q) => q.id) ?? [];
      if (questionIds.join() !== before.join()) return api.setTrainingLessonQuestions(saved.id, questionIds);
      return saved;
    },
    onSuccess: (l) => {
      done(l);
      if (!lesson) onClose();
    },
  });
  const publish = useMutation({ mutationFn: () => api.publishTrainingLesson(lesson?.id ?? ""), onSuccess: done });
  const discard = useMutation({ mutationFn: () => api.discardTrainingLessonUpdate(lesson?.id ?? ""), onSuccess: done });
  const archive = useMutation({ mutationFn: () => api.archiveTrainingLesson(lesson?.id ?? ""), onSuccess: done });
  const visibility = useMutation({
    mutationFn: ({ v, reason }: { v: Visibility; reason: string }) => api.trainingLessonVisibility(lesson?.id ?? "", v, reason),
    onSuccess: done,
  });
  const draft = useMutation({
    mutationFn: () => api.draftTrainingQuestions(lesson?.id ?? "", 4),
    onSuccess: (r) => {
      setQuestionIds((q) => [...q, ...r.created.map((x) => x.id)]);
      invalidate();
    },
  });
  const media = useQuery({
    queryKey: trainingKeys.media({ topic: null, kind: null }),
    queryFn: ({ signal }) => api.trainingMedia({ topic: null, kind: null }, signal),
  });
  const bank = useQuery({
    queryKey: trainingKeys.questions({ topic: null, review: null, q: "" }),
    queryFn: ({ signal }) => api.trainingQuestions({ topic: null, review: null, q: "" }, signal),
  });
  const candidates = (bank.data ?? []).filter(
    (q) => questionIds.includes(q.id) || q.topic_ids.some((x) => form.topic_ids.includes(x)),
  );
  const submit = (e: SyntheticEvent) => {
    e.preventDefault();
    save.mutate();
  };
  const busy = save.isPending || publish.isPending || discard.isPending;
  return (
    <form className="card training-form training-lesson" onSubmit={submit} noValidate>
      <div className="training-form__head">
        <h3>{lesson ? lesson.title : t("training.newLesson")}</h3>
        {lesson && <LessonState row={{ ...lesson, has_update: lesson.pending !== null, quiz_short: false }} />}
        {lesson?.title.startsWith("[SIM]") && <SimTag show />}
      </div>
      {published && lesson.pending && (
        <p className="alert alert--warn" role="status">
          {t("training.heldNote", { who: lesson.pending_by_name ?? "—", at: lesson.pending_at ? fmt.dateTime(lesson.pending_at) : "" })}
        </p>
      )}
      {published && !lesson.pending && meta.can.edit && <p className="muted">{t("training.publishedEditNote")}</p>}
      <fieldset disabled={readOnly} className="form-grid">
        <Field id={ids.title} label={t("training.col.title")} wide>
          <input id={ids.title} dir="auto" required value={form.title} maxLength={200} onChange={(e) => set("title", e.target.value)} />
        </Field>
        <Field id={ids.summary} label={t("training.summary")} wide>
          <textarea id={ids.summary} rows={2} value={form.summary ?? ""} maxLength={1000} onChange={(e) => set("summary", e.target.value)} />
        </Field>
        <Field id={ids.axes} label={t("training.axes")} wide>
          <TopicPicker id={ids.axes} value={form.topic_ids} onChange={(v) => set("topic_ids", v)} />
        </Field>
        <div className="field field--wide">
          <span id={ids.skills} className="label">
            {t("training.skills")}
          </span>
          <SkillPicker id={ids.skills} meta={meta} value={form.skill_keys} onChange={(v) => set("skill_keys", v)} />
        </div>
        <Field id={ids.minutes} label={t("training.lessonMinutes")}>
          <Stepper id={ids.minutes} value={form.minutes} min={1} max={30} onChange={(v) => set("minutes", v)} />
        </Field>
      </fieldset>
      <fieldset disabled={readOnly} className="training-paragraphs">
        <legend>{t("training.paragraphs")}</legend>
        {form.paragraphs.map((p, i) => (
          <div key={i} className="training-paragraph">
            <input
              aria-label={t("training.paragraphTitle", { n: i + 1 })}
              dir="auto"
              value={p.title}
              maxLength={200}
              placeholder={t("training.paragraphTitle", { n: i + 1 })}
              onChange={(e) => set("paragraphs", form.paragraphs.map((x, j) => (j === i ? { ...x, title: e.target.value } : x)))}
            />
            <textarea
              aria-label={t("training.paragraphBody", { n: i + 1 })}
              dir="auto"
              rows={3}
              value={p.body}
              maxLength={4000}
              onChange={(e) => set("paragraphs", form.paragraphs.map((x, j) => (j === i ? { ...x, body: e.target.value } : x)))}
            />
            {form.paragraphs.length > 1 && (
              <button
                type="button"
                className="btn btn--small btn--ghost"
                onClick={() => set("paragraphs", form.paragraphs.filter((_, j) => j !== i))}
              >
                {t("training.removeParagraph")}
              </button>
            )}
          </div>
        ))}
        {form.paragraphs.length < 12 && (
          <button type="button" className="btn btn--small" onClick={() => set("paragraphs", [...form.paragraphs, { title: "", body: "" }])}>
            {t("training.addParagraph")}
          </button>
        )}
      </fieldset>
      <fieldset disabled={readOnly} className="training-attach">
        <legend>{t("training.shelf.media")}</legend>
        <ul className="training-checklist">
          {(media.data ?? [])
            .filter((m) => m.state === "ready" && (form.media_ids.includes(m.id) || m.topic_ids.some((x) => form.topic_ids.includes(x))))
            .map((m) => (
              <li key={m.id}>
                <label>
                  <input
                    type="checkbox"
                    checked={form.media_ids.includes(m.id)}
                    onChange={(e) =>
                      set("media_ids", e.target.checked ? [...form.media_ids, m.id] : form.media_ids.filter((x) => x !== m.id))
                    }
                  />{" "}
                  {t(`training.mediaKind.${m.kind}`)} · {m.title}
                </label>
              </li>
            ))}
        </ul>
      </fieldset>
      <fieldset disabled={readOnly} className="training-attach">
        <legend>
          {t("training.quiz")} ({questionIds.length}, {t("training.minQuestions", { n: MIN_QUESTIONS })})
        </legend>
        <ul className="training-checklist">
          {candidates.map((q) => (
            <li key={q.id}>
              <label>
                <input
                  type="checkbox"
                  checked={questionIds.includes(q.id)}
                  onChange={(e) => setQuestionIds(e.target.checked ? [...questionIds, q.id] : questionIds.filter((x) => x !== q.id))}
                />{" "}
                <span dir="auto">{q.text}</span>
              </label>
              <QuestionTags q={q} />
            </li>
          ))}
          {candidates.length === 0 && <li className="muted">{t("training.noQuestionsInAxes")}</li>}
        </ul>
        {lesson && meta.can.ai_questions && meta.ai_available && (
          <button type="button" className="btn btn--small" disabled={draft.isPending} onClick={() => draft.mutate()}>
            {t("training.aiDraft")}
          </button>
        )}
      </fieldset>
      <Problem error={save.error ?? publish.error ?? discard.error ?? archive.error ?? visibility.error ?? draft.error} />
      <div className="actions">
        {meta.can.edit && (
          <button type="submit" className="btn btn--primary" disabled={busy || form.title.trim().length < 3}>
            {published ? t("training.saveUpdate") : t("aiSettings.save")}
          </button>
        )}
        {lesson && meta.can.edit && lesson.state === "draft" && (
          <button type="button" className="btn" disabled={busy} onClick={() => publish.mutate()}>
            {t("training.publish")}
          </button>
        )}
        {lesson && meta.can.edit && published && lesson.pending && (
          <>
            <button type="button" className="btn btn--primary" disabled={busy} onClick={() => publish.mutate()}>
              {t("training.publishUpdate")}
            </button>
            <button type="button" className="btn btn--ghost" disabled={busy} onClick={() => discard.mutate()}>
              {t("training.discardUpdate")}
            </button>
          </>
        )}
        {lesson && meta.can.visibility && (
          <VisibilityControl value={lesson.visibility} pending={visibility.isPending} onChange={(v, reason) => visibility.mutate({ v, reason })} />
        )}
        {lesson && meta.can.edit && lesson.state !== "archived" && (
          <button type="button" className="btn btn--ghost" onClick={() => archive.mutate()}>
            {t("training.archive")}
          </button>
        )}
        <button type="button" className="btn" onClick={onClose}>
          {t("training.close")}
        </button>
      </div>
    </form>
  );
}

// ---------------------------------------------------------------- the bank of questions with their answers

function QuestionTags({ q }: { q: Question }) {
  const { t } = useTranslation();
  return (
    <span className="training-states">
      {q.pending && <span className="tag training-held">{t("training.questionHeld")}</span>}
      {q.review !== "approved" && <span className={`tag training-review--${q.review}`}>{t(`training.review.${q.review}`)}</span>}
      {q.origin === "ai" && <span className="tag">{t("training.origin.ai")}</span>}
      {q.tags.includes("SIM") && <SimTag show />}
      <VisibilityTag v={q.visibility} />
    </span>
  );
}

function QuestionsShelf({ meta, topic, withFilters }: { meta: Meta; topic: string | null; withFilters?: boolean }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const { pathOf, topics } = useTopics();
  const ids = { q: useId(), review: useId(), axis: useId() };
  const [text, setText] = useState("");
  const [review, setReview] = useState("");
  const [axis, setAxis] = useState(topic ?? "");
  const [adding, setAdding] = useState(false);
  const q = useDebounced(text, 350);
  const filters = { topic: withFilters ? axis || null : topic, review: review || null, q };
  const list = useQuery({ queryKey: trainingKeys.questions(filters), queryFn: ({ signal }) => api.trainingQuestions(filters, signal) });
  return (
    <>
      <section className="filters card" aria-label={t("training.filters")}>
        <div className="filters__row">
          <Field id={ids.q} label={t("training.search")}>
            <input id={ids.q} type="search" value={text} maxLength={100} onChange={(e) => setText(e.target.value)} />
          </Field>
          {withFilters && (
            <Field id={ids.axis} label={t("training.axes")}>
              <select id={ids.axis} value={axis} onChange={(e) => setAxis(e.target.value)}>
                <option value="">{t("training.allAxes")}</option>
                {topics.map((x) => (
                  <option key={x.id} value={x.id}>
                    {pathOf(x.id)}
                  </option>
                ))}
              </select>
            </Field>
          )}
          <Field id={ids.review} label={t("training.reviewState")}>
            <select id={ids.review} value={review} onChange={(e) => setReview(e.target.value)}>
              <option value="">{t("training.any")}</option>
              {(["approved", "pending", "rejected"] as const).map((r) => (
                <option key={r} value={r}>
                  {t(`training.review.${r}`)}
                </option>
              ))}
            </select>
          </Field>
        </div>
        {meta.can.bank && (
          <div className="actions">
            <button type="button" className="btn btn--primary" onClick={() => setAdding(true)}>
              {t("training.newQuestion")}
            </button>
            <ImportQuestions />
          </div>
        )}
      </section>
      {adding && <QuestionForm meta={meta} question={null} topic={filters.topic} onDone={() => setAdding(false)} />}
      {list.isPending && <Loading />}
      {list.isError && <ErrorBox error={list.error} onRetry={() => void list.refetch()} />}
      {list.data?.length === 0 && <p className="card empty">{t("training.noQuestions")}</p>}
      <ol className="training-questions">
        {list.data?.map((x) => <QuestionCard key={x.id} meta={meta} q={x} />)}
      </ol>
    </>
  );
}

function QuestionCard({ meta, q }: { meta: Meta; q: Question }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const { pathOf } = useTopics();
  const invalidate = useInvalidate();
  const [editing, setEditing] = useState(false);
  const publish = useMutation({ mutationFn: () => api.publishTrainingQuestion(q.id), onSuccess: invalidate });
  const discard = useMutation({ mutationFn: () => api.discardTrainingQuestionUpdate(q.id), onSuccess: invalidate });
  const review = useMutation({
    mutationFn: (decision: "approve" | "reject") => api.reviewTrainingQuestion(q.id, decision, decision === "reject" ? t("training.rejectedReason") : null),
    onSuccess: invalidate,
  });
  const visibility = useMutation({
    mutationFn: ({ v, reason }: { v: Visibility; reason: string }) => api.trainingQuestionVisibility(q.id, v, reason),
    onSuccess: invalidate,
  });
  const shown = questionInput(q);
  return (
    <li className="card training-question">
      <div className="training-question__head">
        <p dir="auto" className="training-question__text">
          {q.text}
        </p>
        <QuestionTags q={q} />
      </div>
      <ol className="training-options" type="a">
        {q.options.map((o, i) => (
          <li key={i} className={i === q.correct ? "training-option--right" : undefined}>
            <span dir="auto">{o}</span>
            {i === q.correct && <span className="tag tag--ready">{t("training.rightAnswer")}</span>}
          </li>
        ))}
      </ol>
      {q.explanation && <p className="muted">{t("training.why", { text: q.explanation })}</p>}
      <p className="cell-sub">
        {q.topic_ids.map((id) => pathOf(id)).join("، ") || t("training.noAxis")} · {t(`training.difficulty.${q.difficulty}`)} · v{q.version}
        {q.right_pct !== null && ` · ${t("training.rightPct", { pct: q.right_pct, n: q.answered })}`}
      </p>
      {q.pending && (
        <div className="alert alert--warn" role="status">
          <p>{t("training.questionHeldNote")}</p>
          <p dir="auto">
            <strong>{t("training.newWording")}</strong> {shown.text}
          </p>
        </div>
      )}
      <Problem error={publish.error ?? discard.error ?? review.error ?? visibility.error} />
      {meta.can.bank && (
        <div className="actions">
          <button type="button" className="btn btn--small" onClick={() => setEditing((e) => !e)}>
            {t("training.edit")}
          </button>
          {q.pending && (
            <>
              <button type="button" className="btn btn--small btn--primary" onClick={() => publish.mutate()}>
                {t("training.publishUpdate")}
              </button>
              <button type="button" className="btn btn--small btn--ghost" onClick={() => discard.mutate()}>
                {t("training.discardUpdate")}
              </button>
            </>
          )}
          {q.review === "pending" && (
            <>
              <button type="button" className="btn btn--small btn--primary" onClick={() => review.mutate("approve")}>
                {t("training.approve")}
              </button>
              <button type="button" className="btn btn--small btn--ghost" onClick={() => review.mutate("reject")}>
                {t("training.reject")}
              </button>
            </>
          )}
          {meta.can.visibility && (
            <VisibilityControl value={q.visibility} pending={visibility.isPending} onChange={(v, reason) => visibility.mutate({ v, reason })} />
          )}
        </div>
      )}
      {editing && <QuestionForm meta={meta} question={q} topic={null} onDone={() => setEditing(false)} />}
    </li>
  );
}

function QuestionForm({ meta, question, topic, onDone }: { meta: Meta; question: Question | null; topic: string | null; onDone: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const invalidate = useInvalidate();
  const ids = { text: useId(), why: useId(), axes: useId(), skills: useId(), difficulty: useId() };
  const [form, setForm] = useState<QuestionInput>(
    question
      ? questionInput(question)
      : { text: "", options: ["", "", ""], correct: 0, explanation: null, skill_keys: [], topic_ids: topic ? [topic] : [], tags: [], difficulty: "medium" },
  );
  const set = <K extends keyof QuestionInput>(k: K, v: QuestionInput[K]) => setForm((f) => ({ ...f, [k]: v }));
  const save = useMutation({
    mutationFn: () => {
      const body = { ...form, options: form.options.map((o) => o.trim()).filter(Boolean) };
      return question ? api.updateTrainingQuestion(question.id, body) : api.createTrainingQuestion(body);
    },
    onSuccess: () => {
      invalidate();
      onDone();
    },
  });
  const valid = form.text.trim().length >= 5 && form.options.filter((o) => o.trim()).length >= 2 && (form.options[form.correct] ?? "").trim() !== "";
  const submit = (e: SyntheticEvent) => {
    e.preventDefault();
    save.mutate();
  };
  return (
    <form className="card training-form" onSubmit={submit} noValidate>
      <h3>{question ? t("training.editQuestion") : t("training.newQuestion")}</h3>
      {question && question.lessons > 0 && <p className="muted">{t("training.questionEditNote")}</p>}
      <div className="form-grid">
        <Field id={ids.text} label={t("training.questionText")} wide>
          <textarea id={ids.text} dir="auto" rows={2} required value={form.text} maxLength={500} onChange={(e) => set("text", e.target.value)} />
        </Field>
        <fieldset className="field field--wide training-option-inputs">
          <legend>{t("training.optionsAndAnswer")}</legend>
          {form.options.map((o, i) => (
            <div key={i} className="training-option-input">
              <input
                type="radio"
                name={`${ids.text}-right`}
                checked={form.correct === i}
                aria-label={t("training.markRight", { n: i + 1 })}
                onChange={() => set("correct", i)}
              />
              <input
                dir="auto"
                value={o}
                maxLength={300}
                aria-label={t("training.option", { n: i + 1 })}
                placeholder={t("training.option", { n: i + 1 })}
                onChange={(e) => set("options", form.options.map((x, j) => (j === i ? e.target.value : x)))}
              />
              {form.options.length > 2 && (
                <button
                  type="button"
                  className="btn btn--small btn--ghost"
                  aria-label={t("training.removeOption", { n: i + 1 })}
                  onClick={() => {
                    set("options", form.options.filter((_, j) => j !== i));
                    if (form.correct >= i && form.correct > 0) set("correct", form.correct - 1);
                  }}
                >
                  ×
                </button>
              )}
            </div>
          ))}
          {form.options.length < 6 && (
            <button type="button" className="btn btn--small" onClick={() => set("options", [...form.options, ""])}>
              {t("training.addOption")}
            </button>
          )}
        </fieldset>
        <Field id={ids.why} label={t("training.explanation")} wide>
          <textarea id={ids.why} dir="auto" rows={2} value={form.explanation ?? ""} maxLength={1000} onChange={(e) => set("explanation", e.target.value)} />
        </Field>
        <Field id={ids.axes} label={t("training.axes")} wide>
          <TopicPicker id={ids.axes} value={form.topic_ids} onChange={(v) => set("topic_ids", v)} />
        </Field>
        <div className="field field--wide">
          <span id={ids.skills} className="label">
            {t("training.skills")}
          </span>
          <SkillPicker id={ids.skills} meta={meta} value={form.skill_keys} onChange={(v) => set("skill_keys", v)} />
        </div>
        <Field id={ids.difficulty} label={t("training.difficultyLabel")}>
          <select id={ids.difficulty} value={form.difficulty} onChange={(e) => set("difficulty", e.target.value as QuestionInput["difficulty"])}>
            {(["easy", "medium", "hard"] as const).map((d) => (
              <option key={d} value={d}>
                {t(`training.difficulty.${d}`)}
              </option>
            ))}
          </select>
        </Field>
      </div>
      <Problem error={save.error} />
      <div className="actions">
        <button type="submit" className="btn btn--primary" disabled={save.isPending || !valid}>
          {question && question.lessons > 0 ? t("training.saveUpdate") : t("aiSettings.save")}
        </button>
        <button type="button" className="btn" onClick={onDone}>
          {t("common.cancel")}
        </button>
      </div>
    </form>
  );
}

function ImportQuestions() {
  const { t } = useTranslation();
  const { api } = useServices();
  const invalidate = useInvalidate();
  const input = useRef<HTMLInputElement>(null);
  const run = useMutation({ mutationFn: (file: File) => api.importTrainingQuestions(file, null), onSuccess: invalidate });
  return (
    <>
      <button type="button" className="btn" onClick={() => input.current?.click()} disabled={run.isPending}>
        {t("training.importXlsx")}
      </button>
      <input
        ref={input}
        type="file"
        hidden
        accept=".xlsx"
        aria-label={t("training.importXlsx")}
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) run.mutate(f);
          e.target.value = "";
        }}
      />
      {run.data && (
        <span role="status" className="muted">
          {t("training.imported", { created: run.data.created, skipped: run.data.skipped.length })}
        </span>
      )}
      <Problem error={run.error} />
    </>
  );
}

// ---------------------------------------------------------------- videos and PDF files

function MediaShelf({ meta, topic }: { meta: Meta; topic: string | null }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const { pathOf } = useTopics();
  const [kind, setKind] = useState<MediaKind | null>(null);
  const filters = { topic, kind };
  const list = useQuery({
    queryKey: trainingKeys.media(filters),
    queryFn: ({ signal }) => api.trainingMedia(filters, signal),
    refetchInterval: (q) => (q.state.data?.some((m) => m.state === "verifying" || m.state === "processing") ? 5000 : false),
  });
  return (
    <>
      <div className="card training-media-head">
        <div className="segmented" role="group" aria-label={t("training.mediaKindLabel")}>
          {([null, "video", "pdf"] as const).map((k) => (
            <button
              key={k ?? "all"}
              type="button"
              aria-pressed={kind === k}
              className={`segmented__item${kind === k ? " segmented__item--on" : ""}`}
              onClick={() => setKind(k)}
            >
              {k ? t(`training.mediaKind.${k}`) : t("training.any")}
            </button>
          ))}
        </div>
        {meta.can.upload && <UploadMedia topic={topic} replaces={null} />}
      </div>
      {list.isPending && <Loading />}
      {list.isError && <ErrorBox error={list.error} onRetry={() => void list.refetch()} />}
      {list.data?.length === 0 && <p className="card empty">{t("training.noMedia")}</p>}
      <ul className="training-media">
        {list.data?.map((m) => (
          <MediaCard key={m.id} meta={meta} m={m} path={m.topic_ids.map((id) => pathOf(id)).join("، ")} size={fmt.bytes(m.bytes)} />
        ))}
      </ul>
    </>
  );
}

function MediaCard({ meta, m, path, size }: { meta: Meta; m: Media; path: string; size: string }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const invalidate = useInvalidate();
  const [replacing, setReplacing] = useState(false);
  const toggle = useMutation({
    mutationFn: () =>
      api.updateTrainingMedia(m.id, {
        title: m.title,
        skill_keys: m.skill_keys,
        kind_keys: m.kind_keys,
        topic_ids: m.topic_ids,
        source: m.source,
        chapters: m.chapters,
        published: !m.published,
        gouvernorat_code: m.gouvernorat_code,
      }),
    onSuccess: invalidate,
  });
  const visibility = useMutation({
    mutationFn: ({ v, reason }: { v: Visibility; reason: string }) => api.trainingMediaVisibility(m.id, v, reason),
    onSuccess: invalidate,
  });
  const open = useMutation({
    mutationFn: () => api.trainingMediaUrl(m.id),
    onSuccess: (r) => window.open(r.url, "_blank", "noopener"),
  });
  return (
    <li className="card training-media__item">
      <div className="training-question__head">
        <strong dir="auto">{m.title}</strong>
        <span className="training-states">
          <span className="tag">{t(`training.mediaKind.${m.kind}`)}</span>
          <span className={`tag training-media-state--${m.state}`}>{t(`training.mediaState.${m.state}`)}</span>
          {m.replaces_id && !m.published && m.state === "ready" && <span className="tag training-held">{t("training.newVersionHeld")}</span>}
          {m.published ? <span className="tag tag--ready">{t("training.published")}</span> : null}
          <VisibilityTag v={m.visibility} />
        </span>
      </div>
      <p className="cell-sub">
        {path || t("training.noAxis")} · v{m.version} · {size}
        {m.duration_s !== null && ` · ${t("training.duration", { s: m.duration_s })}`}
        {m.pages !== null && ` · ${t("training.pages", { n: m.pages })}`}
        {` · ${t("training.inLessons", { n: m.lessons })}`}
      </p>
      <Problem error={toggle.error ?? visibility.error ?? open.error} />
      <div className="actions">
        {m.state === "ready" && (
          <button type="button" className="btn btn--small" onClick={() => open.mutate()}>
            {t("training.open")}
          </button>
        )}
        {meta.can.upload && m.state === "ready" && (
          <button type="button" className="btn btn--small btn--primary" onClick={() => toggle.mutate()}>
            {m.published ? t("training.unpublish") : m.replaces_id ? t("training.publishUpdate") : t("training.publish")}
          </button>
        )}
        {meta.can.upload && m.state === "ready" && m.published && (
          <button type="button" className="btn btn--small" onClick={() => setReplacing((r) => !r)}>
            {t("training.newVersion")}
          </button>
        )}
        {meta.can.visibility && (
          <VisibilityControl value={m.visibility} pending={visibility.isPending} onChange={(v, reason) => visibility.mutate({ v, reason })} />
        )}
      </div>
      {replacing && <UploadMedia topic={null} replaces={m} />}
    </li>
  );
}

type UploadPhase =
  | { phase: "idle" }
  | { phase: "hashing" | "uploading"; done: number; total: number }
  | { phase: "sent" }
  | { phase: "error"; error: unknown };

/** A video or a PDF from the computer: checked, hashed in the browser, then sent through tus (resumable). The server
 * verifies the hash, makes the phones' copy, and the medium waits unpublished until a person publishes it. */
function UploadMedia({ topic, replaces }: { topic: string | null; replaces: Media | null }) {
  const { t } = useTranslation();
  const { auth } = useServices();
  const invalidate = useInvalidate();
  const ids = { file: useId(), title: useId(), axes: useId() };
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [axes, setAxes] = useState<string[]>(topic ? [topic] : []);
  const [state, setState] = useState<UploadPhase>({ phase: "idle" });
  const upload = useRef<TusUpload | null>(null);
  const kindOf = (f: File): MediaKind | null => (f.type === "application/pdf" ? "pdf" : f.type.startsWith("video/") ? "video" : null);
  const start = async () => {
    if (!file) return;
    const kind = kindOf(file);
    if (!kind) {
      setState({ phase: "error", error: new Error("unsupported") });
      return;
    }
    try {
      setState({ phase: "hashing", done: 0, total: file.size });
      const sha256 = await sha256Hex(file, { onProgress: (done, total) => setState({ phase: "hashing", done, total }) });
      upload.current = new TusUpload({
        endpoint: config.tusEndpoint,
        file,
        metadata: {
          target: TUS_TARGET,
          kind,
          filetype: file.type,
          sha256,
          filename: file.name,
          title: title.trim() || null,
          topic_ids: axes.join(",") || null,
          replaces_id: replaces?.id ?? null,
        },
        headers: (): Record<string, string> => {
          const token = auth.getAccessToken();
          return token ? { Authorization: `Bearer ${token}` } : {};
        },
        renewAuth: async () => !!(await auth.renew().catch(() => null)),
        onProgress: (done, total) => setState({ phase: "uploading", done, total }),
      });
      await upload.current.start();
      setState({ phase: "sent" });
      setFile(null);
      invalidate();
    } catch (error) {
      setState({ phase: "error", error });
    }
  };
  const busy = state.phase === "hashing" || state.phase === "uploading";
  return (
    <div className="training-upload">
      <div className="form-grid">
        <Field id={ids.file} label={replaces ? t("training.newVersionOf", { title: replaces.title }) : t("training.uploadFile")}>
          <input
            id={ids.file}
            type="file"
            accept="video/mp4,video/quicktime,video/webm,application/pdf"
            disabled={busy}
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          />
        </Field>
        {!replaces && (
          <>
            <Field id={ids.title} label={t("training.col.title")}>
              <input id={ids.title} dir="auto" value={title} maxLength={200} onChange={(e) => setTitle(e.target.value)} />
            </Field>
            <Field id={ids.axes} label={t("training.axes")} wide>
              <TopicPicker id={ids.axes} value={axes} onChange={setAxes} />
            </Field>
          </>
        )}
      </div>
      {busy && (
        <progress max={state.total} value={state.done} aria-label={t(`training.upload.${state.phase}`)}>
          {Math.round((100 * state.done) / Math.max(1, state.total))}%
        </progress>
      )}
      {state.phase === "sent" && (
        <p role="status" className="alert alert--info">
          {t("training.upload.sent")}
        </p>
      )}
      {state.phase === "error" && (
        <p role="alert" className="alert alert--error">
          {t("training.upload.failed")}
        </p>
      )}
      <div className="actions">
        <button type="button" className="btn btn--primary" disabled={!file || busy} onClick={() => void start()}>
          {t("training.upload.start")}
        </button>
        {busy && (
          <button type="button" className="btn btn--ghost" onClick={() => upload.current?.pause()}>
            {t("training.upload.pause")}
          </button>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- campaigns (four steps)

function CampaignsTab({ meta }: { meta: Meta }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const invalidate = useInvalidate();
  const [launching, setLaunching] = useState(false);
  const list = useQuery({ queryKey: trainingKeys.campaigns, queryFn: ({ signal }) => api.trainingCampaigns(signal) });
  const close = useMutation({ mutationFn: (id: string) => api.closeTrainingCampaign(id), onSuccess: invalidate });
  return (
    <>
      {meta.can.campaign && !launching && (
        <div className="actions">
          <button type="button" className="btn btn--primary" onClick={() => setLaunching(true)}>
            {t("training.launchCampaign")}
          </button>
        </div>
      )}
      {launching && <CampaignWizard meta={meta} onDone={() => setLaunching(false)} />}
      {list.isPending && <Loading />}
      {list.isError && <ErrorBox error={list.error} onRetry={() => void list.refetch()} />}
      {list.data?.length === 0 && <p className="card empty">{t("training.noCampaigns")}</p>}
      {list.data && list.data.length > 0 && (
        <div className="table-wrap card">
          <table className="table">
            <caption className="visually-hidden">{t("training.tabs.campaigns")}</caption>
            <thead>
              <tr>
                <th scope="col">{t("training.col.title")}</th>
                <th scope="col">{t("training.col.lessons")}</th>
                <th scope="col">{t("training.col.agents")}</th>
                <th scope="col">{t("training.col.due")}</th>
                <th scope="col">{t("training.col.progress")}</th>
                <th scope="col">{t("training.col.state")}</th>
              </tr>
            </thead>
            <tbody>
              {list.data.map((c) => (
                <tr key={c.id}>
                  <td dir="auto">
                    {c.title}
                    <span className="cell-sub">{t(`training.source.${c.source_kind}`)}</span>
                  </td>
                  <td>{c.lesson_titles.join("، ")}</td>
                  <td>{c.agents}</td>
                  <td>{fmt.date(c.due)}</td>
                  <td>
                    <progress max={100} value={c.pct} aria-label={t("training.col.progress")} /> {c.pct}%
                    <span className="cell-sub">{t("training.inTime", { n: c.done_in_time, of: c.assigned })}</span>
                  </td>
                  <td>
                    {t(`training.campaignState.${c.state}`)}
                    {c.state === "active" && meta.can.campaign && (
                      <button type="button" className="btn btn--small btn--ghost" onClick={() => close.mutate(c.id)}>
                        {t("training.closeCampaign")}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}

function CampaignWizard({ meta, onDone }: { meta: Meta; onDone: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const invalidate = useInvalidate();
  const ids = { title: useId(), source: useId(), ref: useId(), due: useId(), skills: useId() };
  const [step, setStep] = useState(1);
  const [form, setForm] = useState<CampaignInput>({
    title: "",
    source_kind: "protocol",
    source_ref: null,
    lesson_ids: [],
    skill_keys: [],
    unit_ids: [],
    target_gouvernorats: [],
    due: dayFrom(30),
  });
  const set = <K extends keyof CampaignInput>(k: K, v: CampaignInput[K]) => setForm((f) => ({ ...f, [k]: v }));
  const lessons = useQuery({ queryKey: trainingKeys.lessons(null), queryFn: ({ signal }) => api.trainingLessons(null, signal) });
  const live = (lessons.data ?? []).filter((l) => l.state === "published" && l.visibility === "shown");
  const launch = useMutation({
    mutationFn: () => api.launchTrainingCampaign(form),
    onSuccess: () => {
      invalidate();
      onDone();
    },
  });
  const ok = [form.title.trim().length >= 3, form.lesson_ids.length > 0, true, !!form.due];
  return (
    <section className="card training-form" aria-label={t("training.launchCampaign")}>
      <ol className="step-bar" aria-label={t("training.steps")}>
        {[1, 2, 3, 4].map((n) => (
          <li key={n} className={n <= step ? "step-bar__step step-bar__step--done" : "step-bar__step"} aria-current={n === step ? "step" : undefined}>
            {t(`training.step.${n}`)}
          </li>
        ))}
      </ol>
      {step === 1 && (
        <div className="form-grid">
          <Field id={ids.title} label={t("training.col.title")} wide>
            <input id={ids.title} dir="auto" value={form.title} maxLength={200} onChange={(e) => set("title", e.target.value)} />
          </Field>
          <Field id={ids.source} label={t("training.sourceLabel")}>
            <select id={ids.source} value={form.source_kind} onChange={(e) => set("source_kind", e.target.value as SourceKind)}>
              {SOURCE_KINDS.map((k) => (
                <option key={k} value={k}>
                  {t(`training.source.${k}`)}
                </option>
              ))}
            </select>
          </Field>
          <Field id={ids.ref} label={t("training.sourceRef")}>
            <input id={ids.ref} dir="auto" value={form.source_ref ?? ""} maxLength={200} onChange={(e) => set("source_ref", e.target.value)} />
          </Field>
        </div>
      )}
      {step === 2 && (
        <ul className="training-checklist">
          {live.map((l) => (
            <li key={l.id}>
              <label>
                <input
                  type="checkbox"
                  checked={form.lesson_ids.includes(l.id)}
                  onChange={(e) => set("lesson_ids", e.target.checked ? [...form.lesson_ids, l.id].slice(0, 10) : form.lesson_ids.filter((x) => x !== l.id))}
                />{" "}
                <span dir="auto">{l.title}</span>
              </label>
            </li>
          ))}
          {live.length === 0 && <li className="muted">{t("training.noLessons")}</li>}
        </ul>
      )}
      {step === 3 && (
        <div className="form-grid">
          <div className="field field--wide">
            <span id={ids.skills} className="label">
              {t("training.targetSkills")}
            </span>
            <SkillPicker id={ids.skills} meta={meta} value={form.skill_keys} onChange={(v) => set("skill_keys", v)} />
          </div>
          <fieldset className="field field--wide">
            <legend>{t("training.targetUnits")}</legend>
            <ul className="training-checklist training-checklist--cols">
              {meta.units.map((u) => (
                <li key={u.id}>
                  <label>
                    <input
                      type="checkbox"
                      checked={form.unit_ids.includes(u.id)}
                      onChange={(e) => set("unit_ids", e.target.checked ? [...form.unit_ids, u.id] : form.unit_ids.filter((x) => x !== u.id))}
                    />{" "}
                    {u.name_ar}
                  </label>
                </li>
              ))}
            </ul>
          </fieldset>
          <p className="muted field--wide">{t("training.targetNote")}</p>
        </div>
      )}
      {step === 4 && (
        <div className="form-grid">
          <Field id={ids.due} label={t("training.col.due")}>
            <input id={ids.due} type="date" value={form.due} onChange={(e) => set("due", e.target.value)} />
          </Field>
          <p className="field--wide">
            {t("training.campaignSummary", {
              title: form.title,
              lessons: form.lesson_ids.length,
              skills: form.skill_keys.length || t("training.allSkills"),
              units: form.unit_ids.length || t("training.allUnits"),
            })}
          </p>
        </div>
      )}
      <Problem error={launch.error} />
      <div className="actions">
        {step > 1 && (
          <button type="button" className="btn" onClick={() => setStep(step - 1)}>
            {t("training.back")}
          </button>
        )}
        {step < 4 && (
          <button type="button" className="btn btn--primary" disabled={!ok[step - 1]} onClick={() => setStep(step + 1)}>
            {t("training.next")}
          </button>
        )}
        {step === 4 && (
          <button type="button" className="btn btn--primary" disabled={launch.isPending || !ok.every(Boolean)} onClick={() => launch.mutate()}>
            {t("training.launch")}
          </button>
        )}
        <button type="button" className="btn btn--ghost" onClick={onDone}>
          {t("common.cancel")}
        </button>
      </div>
    </section>
  );
}

// ---------------------------------------------------------------- follow-up of the centres

function Kpi({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="card kpi">
      <span className="kpi__value">{value}</span>
      <span className="kpi__label">{label}</span>
    </div>
  );
}

function BoardTab() {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const board = useQuery({ queryKey: trainingKeys.board(null), queryFn: ({ signal }) => api.trainingBoard(null, signal) });
  if (board.isPending) return <Loading />;
  if (board.isError) return <ErrorBox error={board.error} onRetry={() => void board.refetch()} />;
  const b = board.data;
  const pct = (v: number | null) => (v === null ? "—" : `${v}%`);
  return (
    <>
      <div className="kpis">
        <Kpi label={t("training.kpi.inTime")} value={pct(b.in_time_pct)} />
        <Kpi label={t("training.kpi.open")} value={b.open} />
        <Kpi label={t("training.kpi.late")} value={b.late} />
        <Kpi label={t("training.kpi.certsSoon")} value={b.certs_soon} />
        <Kpi label={t("training.kpi.firstTry")} value={pct(b.first_try_pct)} />
      </div>
      <section className="card">
        <h2 className="card__title">{t("training.alerts")}</h2>
        {b.alerts.length === 0 && <p className="muted">{t("training.noAlerts")}</p>}
        <ul className="training-alerts">
          {b.alerts.map((a, i) => (
            <li key={`${a.agent_id}-${i}`}>
              <span className={`tag training-alert--${a.kind}`}>{t(`training.alertKind.${a.kind}`)}</span> {a.agent_name}
              {a.unit_name && <span className="cell-sub"> · {a.unit_name}</span>}
              {a.lesson_title && <span className="cell-sub"> · {a.lesson_title}</span>}
              {a.due && <span className="cell-sub"> · {fmt.date(a.due)}</span>}
            </li>
          ))}
        </ul>
      </section>
      <div className="table-wrap card">
        <table className="table">
          <caption>{t("training.byUnit")}</caption>
          <thead>
            <tr>
              <th scope="col">{t("training.col.unit")}</th>
              <th scope="col">{t("training.col.agents")}</th>
              <th scope="col">{t("training.kpi.open")}</th>
              <th scope="col">{t("training.kpi.late")}</th>
              <th scope="col">{t("training.col.done")}</th>
              <th scope="col">{t("training.kpi.inTime")}</th>
            </tr>
          </thead>
          <tbody>
            {b.units.map((u) => (
              <tr key={u.unit_id ?? `g${u.gouvernorat_code}`}>
                <td>{u.unit_name ?? "—"}</td>
                <td>{u.agents}</td>
                <td>{u.open}</td>
                <td>{u.late}</td>
                <td>{u.done}</td>
                <td>{pct(u.in_time_pct)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {b.weak.length > 0 && (
        <section className="card">
          <h2 className="card__title">{t("training.weak")}</h2>
          <ul>
            {b.weak.map((w) => (
              <li key={w.question_id} dir="auto">
                {w.text} <span className="cell-sub">{t("training.rightPct", { pct: w.right_pct, n: w.answered })}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  );
}

// ---------------------------------------------------------------- the results sheet of a period

function ResultsTab({ meta }: { meta: Meta }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const gouvernorats = useGouvernorats();
  const ids = { from: useId(), to: useId(), unit: useId(), status: useId(), gouv: useId() };
  const today = new Date().toISOString().slice(0, 10);
  const [f, setF] = useState<SheetFilters>({
    from: dayFrom(-90),
    to: today,
    gouvernorat: null,
    unit_id: null,
    skill: null,
    campaign_id: null,
    status: null,
  });
  const sheet = useQuery({ queryKey: trainingKeys.sheet(f), queryFn: ({ signal }) => api.trainingSheet(f, signal) });
  const xlsx = useMutation({ mutationFn: () => api.trainingSheetXlsx(f), onSuccess: saveDownload });
  return (
    <>
      <section className="filters card no-print" aria-label={t("training.filters")}>
        <div className="filters__row">
          <Field id={ids.from} label={t("training.from")}>
            <input id={ids.from} type="date" value={f.from} max={f.to} onChange={(e) => setF({ ...f, from: e.target.value })} />
          </Field>
          <Field id={ids.to} label={t("training.to")}>
            <input id={ids.to} type="date" value={f.to} min={f.from} onChange={(e) => setF({ ...f, to: e.target.value })} />
          </Field>
          {meta.can.national && (
            <Field id={ids.gouv} label={t("filters.gouvernorat")}>
              <select id={ids.gouv} value={f.gouvernorat ?? ""} onChange={(e) => setF({ ...f, gouvernorat: e.target.value ? Number(e.target.value) : null })}>
                <option value="">{t("filters.allGouvernorats")}</option>
                {gouvernorats.list.map((g) => (
                  <option key={g.code} value={g.code}>
                    {gouvernorats.nameOf(g.code)}
                  </option>
                ))}
              </select>
            </Field>
          )}
          <Field id={ids.unit} label={t("training.col.unit")}>
            <select id={ids.unit} value={f.unit_id ?? ""} onChange={(e) => setF({ ...f, unit_id: e.target.value || null })}>
              <option value="">{t("training.allUnits")}</option>
              {meta.units.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.name_ar}
                </option>
              ))}
            </select>
          </Field>
          <Field id={ids.status} label={t("training.col.state")}>
            <select id={ids.status} value={f.status ?? ""} onChange={(e) => setF({ ...f, status: (e.target.value || null) as SheetStatus | null })}>
              <option value="">{t("training.any")}</option>
              {SHEET_STATUSES.map((s) => (
                <option key={s} value={s}>
                  {t(`training.status.${s}`)}
                </option>
              ))}
            </select>
          </Field>
        </div>
        <div className="actions">
          <button type="button" className="btn" onClick={() => window.print()}>
            {t("training.printPdf")}
          </button>
          <button type="button" className="btn" disabled={xlsx.isPending} onClick={() => xlsx.mutate()}>
            {t("training.excel")}
          </button>
        </div>
        <Problem error={xlsx.error} />
      </section>
      {sheet.isPending && <Loading />}
      {sheet.isError && <ErrorBox error={sheet.error} onRetry={() => void sheet.refetch()} />}
      {sheet.data && (
        <>
          <h2 className="print-only">{t("training.sheetTitle", { from: fmt.date(sheet.data.period_from), to: fmt.date(sheet.data.period_to) })}</h2>
          <div className="kpis">
            {SHEET_STATUSES.map((s) => (
              <Kpi key={s} label={t(`training.status.${s}`)} value={sheet.data.counts[s] ?? 0} />
            ))}
            <Kpi label={t("training.kpi.inTime")} value={sheet.data.in_time_pct === null ? "—" : `${sheet.data.in_time_pct}%`} />
          </div>
          {sheet.data.truncated && <p className="alert alert--warn">{t("training.truncated")}</p>}
          <div className="table-wrap card">
            <table className="table">
              <caption className="visually-hidden">{t("training.tabs.results")}</caption>
              <thead>
                <tr>
                  <th scope="col">{t("training.col.agent")}</th>
                  <th scope="col">{t("training.col.unit")}</th>
                  <th scope="col">{t("training.col.lesson")}</th>
                  <th scope="col">{t("training.col.reason")}</th>
                  <th scope="col">{t("training.col.due")}</th>
                  <th scope="col">{t("training.col.doneAt")}</th>
                  <th scope="col">{t("training.col.score")}</th>
                  <th scope="col">{t("training.col.state")}</th>
                </tr>
              </thead>
              <tbody>
                {sheet.data.rows.map((r) => (
                  <tr key={r.assignment_id}>
                    <td>
                      {r.agent_name}
                      <span className="cell-sub" dir="ltr">
                        {r.matricule}
                      </span>
                    </td>
                    <td>{r.unit_name ?? "—"}</td>
                    <td dir="auto">{r.lesson_title}</td>
                    <td>{r.campaign_title ?? t(`training.reasonKind.${r.reason}`, { defaultValue: r.reason })}</td>
                    <td>{r.due ? fmt.date(r.due) : "—"}</td>
                    <td>{r.done_at ? fmt.date(r.done_at) : "—"}</td>
                    <td>
                      {r.best_pct === null ? "—" : `${r.best_pct}%`} <span className="cell-sub">×{r.attempts}</span>
                    </td>
                    <td>
                      <span className={`tag training-status--${r.status}`}>{t(`training.status.${r.status}`)}</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </>
  );
}

// ---------------------------------------------------------------- the proposals of the local tools

function SuggestionsTab({ can }: { can: Can }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const navigate = useNavigate();
  const invalidate = useInvalidate();
  const list = useQuery({ queryKey: trainingKeys.suggestions("open"), queryFn: ({ signal }) => api.trainingSuggestions("open", signal) });
  const decide = useMutation({
    mutationFn: ({ id, d }: { id: string; d: "accept" | "dismiss" }) => api.decideTrainingSuggestion(id, d, d === "dismiss" ? t("training.dismissedReason") : null),
    onSuccess: (s) => {
      invalidate();
      if (s.kind === "campaign" && s.state === "accepted") void navigate("/personnel/training/campaigns");
    },
  });
  if (list.isPending) return <Loading />;
  if (list.isError) return <ErrorBox error={list.error} onRetry={() => void list.refetch()} />;
  return (
    <>
      <p className="muted">{t("training.suggestionsIntro")}</p>
      {list.data.length === 0 && <p className="card empty">{t("training.noSuggestions")}</p>}
      <ul className="training-media">
        {list.data.map((s) => (
          <li key={s.id} className="card">
            <div className="training-question__head">
              <strong dir="auto">{s.title}</strong>
              <span className="tag">{t(`training.suggestionKind.${s.kind}`)}</span>
            </div>
            {s.agent_name && <p>{s.agent_name}</p>}
            {s.detail && <p className="muted">{s.detail}</p>}
            {typeof s.evidence.reports === "number" && <p className="cell-sub">{t("training.evidenceReports", { n: s.evidence.reports })}</p>}
            <p className="cell-sub">{fmt.dateTime(s.created_at)}</p>
            {can.suggestions && (
              <div className="actions">
                <button type="button" className="btn btn--small btn--primary" onClick={() => decide.mutate({ id: s.id, d: "accept" })}>
                  {t("training.accept")}
                </button>
                <button type="button" className="btn btn--small btn--ghost" onClick={() => decide.mutate({ id: s.id, d: "dismiss" })}>
                  {t("training.dismiss")}
                </button>
              </div>
            )}
          </li>
        ))}
      </ul>
      <Problem error={decide.error} />
    </>
  );
}

// ---------------------------------------------------------------- training times in the duties

function SlotsTab({ meta }: { meta: Meta }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const invalidate = useInvalidate();
  const ids = { unit: useId(), at: useId(), minutes: useId(), note: useId() };
  const [unit, setUnit] = useState("");
  const [at, setAt] = useState("");
  const [minutes, setMinutes] = useState(25);
  const [note, setNote] = useState("");
  const list = useQuery({ queryKey: trainingKeys.slots, queryFn: ({ signal }) => api.trainingSlots(signal) });
  const create = useMutation({
    mutationFn: () => api.createTrainingSlot({ unit_id: unit, starts_at: new Date(at).toISOString(), minutes, lesson_ids: [], note }),
    onSuccess: () => {
      invalidate();
      setAt("");
      setNote("");
    },
  });
  const cancel = useMutation({ mutationFn: (id: string) => api.cancelTrainingSlot(id, t("training.cancelledReason")), onSuccess: invalidate });
  return (
    <>
      <p className="muted">{t("training.slotsIntro")}</p>
      {meta.can.slots && (
        <section className="card training-form">
          <div className="form-grid">
            <Field id={ids.unit} label={t("training.col.unit")}>
              <select id={ids.unit} value={unit} onChange={(e) => setUnit(e.target.value)}>
                <option value="">—</option>
                {meta.units.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.name_ar}
                  </option>
                ))}
              </select>
            </Field>
            <Field id={ids.at} label={t("training.startsAt")}>
              <input id={ids.at} type="datetime-local" value={at} onChange={(e) => setAt(e.target.value)} />
            </Field>
            <Field id={ids.minutes} label={t("training.lessonMinutes")}>
              <Stepper id={ids.minutes} value={minutes} min={10} max={240} step={5} onChange={setMinutes} />
            </Field>
            <Field id={ids.note} label={t("training.note")}>
              <input id={ids.note} value={note} maxLength={300} onChange={(e) => setNote(e.target.value)} />
            </Field>
          </div>
          <Problem error={create.error ?? cancel.error} />
          <div className="actions">
            <button type="button" className="btn btn--primary" disabled={!unit || !at || create.isPending} onClick={() => create.mutate()}>
              {t("training.bookSlot")}
            </button>
          </div>
        </section>
      )}
      {list.isPending && <Loading />}
      {list.isError && <ErrorBox error={list.error} onRetry={() => void list.refetch()} />}
      {list.data?.length === 0 && <p className="card empty">{t("training.noSlots")}</p>}
      <ul className="training-media">
        {list.data?.map((s) => (
          <li key={s.id} className="card">
            <strong>{s.unit_name}</strong> · {fmt.dateTime(s.starts_at)} · {t("training.minutes", { n: s.minutes })}
            {s.note && <span className="cell-sub"> · {s.note}</span>}
            <span className="tag">{t(`training.slotState.${s.state}`)}</span>
            {meta.can.slots && s.state === "planned" && (
              <button type="button" className="btn btn--small btn--ghost" onClick={() => cancel.mutate(s.id)}>
                {t("training.cancelSlot")}
              </button>
            )}
          </li>
        ))}
      </ul>
    </>
  );
}

// ---------------------------------------------------------------- sync with the apps, and the rules

function SyncTab({ meta }: { meta: Meta }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const sync = useQuery({ queryKey: trainingKeys.sync, queryFn: ({ signal }) => api.trainingSync(signal), refetchInterval: 30000 });
  return (
    <>
      <p className="muted">{t("training.syncIntro")}</p>
      {sync.isPending && <Loading />}
      {sync.isError && <ErrorBox error={sync.error} onRetry={() => void sync.refetch()} />}
      {sync.data && (
        <>
          <div className="kpis">
            <Kpi label={t("training.sync.revision")} value={sync.data.revision} />
            <Kpi label={t("training.sync.current")} value={`${sync.data.devices_current}/${sync.data.devices}`} />
            <Kpi label={t("training.sync.behind")} value={sync.data.devices_behind} />
            <Kpi label={t("training.sync.never")} value={sync.data.devices_never} />
          </div>
          <section className="card">
            <h2 className="card__title">{t("training.sync.held")}</h2>
            <ul>
              <li>{t("training.sync.heldLessons", { n: sync.data.held_lessons })}</li>
              <li>{t("training.sync.heldQuestions", { n: sync.data.held_questions })}</li>
              <li>{t("training.sync.heldMedia", { n: sync.data.held_media })}</li>
              <li>{t("training.sync.short", { n: sync.data.short_lessons })}</li>
            </ul>
            {sync.data.last_sync && <p className="cell-sub">{t("training.sync.last", { at: fmt.dateTime(sync.data.last_sync) })}</p>}
          </section>
        </>
      )}
      {meta.can.settings && <RulesForm meta={meta} />}
    </>
  );
}

const RULES: readonly [keyof SettingInput, number, number][] = [
  ["assign_days", 7, 365],
  ["remind_days", 1, 365],
  ["alert_days", 0, 365],
  ["pass_pct", 50, 100],
  ["max_attempts", 1, 10],
  ["quiz_size", 3, 10],
  ["validity_months", 1, 120],
  ["campaign_repeat", 2, 50],
];

function RulesForm({ meta }: { meta: Meta }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const invalidate = useInvalidate();
  const base = useId();
  const [form, setForm] = useState<SettingInput>(() => {
    const { updated_by_name: _a, updated_at: _b, ...rest } = meta.setting;
    return rest;
  });
  const save = useMutation({ mutationFn: () => api.trainingSettings(form), onSuccess: invalidate });
  return (
    <section className="card training-form">
      <h2 className="card__title">
        {t("training.rules")} <SimTag show />
      </h2>
      <div className="form-grid">
        {RULES.map(([k, min, max]) => (
          <Field key={k} id={`${base}-${k}`} label={t(`training.rule.${k}`)}>
            <Stepper id={`${base}-${k}`} value={form[k]} min={min} max={max} onChange={(v) => setForm({ ...form, [k]: v })} />
          </Field>
        ))}
      </div>
      <Problem error={save.error} />
      <div className="actions">
        <button type="button" className="btn btn--primary" disabled={save.isPending || !meta.can.national} onClick={() => save.mutate()}>
          {t("aiSettings.save")}
        </button>
        {!meta.can.national && <span className="muted">{t("training.nationalOnly")}</span>}
      </div>
    </section>
  );
}

/** The training section of an agent's file (personnel file page): certificates, lessons assigned and attempts. */
export function AgentTrainingSection({ agentId }: { agentId: string }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const lang = useLanguage();
  const byRole = useByRole();
  const allowed = useCan("training.agent", byRole);
  const meta = useMeta(allowed);
  const data = useQuery({
    queryKey: trainingKeys.agent(agentId),
    queryFn: ({ signal }) => api.agentTraining(agentId, signal),
    enabled: allowed,
  });
  if (!allowed) return null;
  const skillName = (k: string) => meta.data?.skills.find((s) => s.key === k)?.name[lang] ?? k;
  return (
    <section className="card training-agent" aria-label={t("training.agentSection")}>
      <h2 className="card__title">{t("training.agentSection")}</h2>
      {data.isPending && <Loading />}
      {data.isError && <ErrorBox error={data.error} onRetry={() => void data.refetch()} />}
      {data.data && (
        <>
          <ul>
            {data.data.skills.map((s) => (
              <li key={s.skill_key}>
                {skillName(s.skill_key)} · {t("training.level", { n: s.level })}
                {s.cert_expires && <span className="cell-sub"> · {t("training.certUntil", { date: fmt.date(s.cert_expires) })}</span>}
                {s.days_left !== null && s.days_left <= 60 && <span className="tag training-alert--cert_soon">{t("training.daysLeft", { n: s.days_left })}</span>}
              </li>
            ))}
          </ul>
          <ul>
            {data.data.assignments.map((a) => (
              <li key={a.id}>
                <span dir="auto">{a.lesson_title}</span> · {t(`training.status.${a.status}`, { defaultValue: a.status })}
                {a.best_pct !== null && <span className="cell-sub"> · {a.best_pct}%</span>}
              </li>
            ))}
            {data.data.assignments.length === 0 && <li className="muted">{t("training.noAssignments")}</li>}
          </ul>
        </>
      )}
    </section>
  );
}
