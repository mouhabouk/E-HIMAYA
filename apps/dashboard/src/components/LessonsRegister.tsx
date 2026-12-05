// covers: self-audit on duplication, item 6 (Yamen 2026-12-05): one register of the lessons learned and
// recommendations. The crisis axes, the securings, the register's documents, the inspections and the virtual
// exercises keep their own lessons; this register reads them together, with their source, and deposits each record's
// lessons into the national memory.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { useServices } from "../context/services";
import { useCan } from "../lib/features";
import { useFormat } from "../lib/hooks";
import { LESSON_SOURCES, lessonKeys, type LessonEntry, type LessonQuery, type LessonSource } from "../lib/lessons";
import { ExportButtons } from "./ExportButtons";
import { ErrorBox, Loading } from "./Feedback";
import { ListSearch } from "./ListSearch";

/** Where the record of a lesson opens. */
function recordLink(e: LessonEntry): string {
  switch (e.source) {
    case "axis":
      return `/axes/${e.parent_id}`;
    case "securing":
      return `/programmes/securings?open=${e.parent_id}`;
    case "register":
      return `/register/${e.parent_id}`;
    case "inspection":
      return `/inspections/records/${e.parent_id}`;
    case "exercise":
      return `/drills/${e.parent_id}`;
    case "incident":
      return `/incidents/${e.parent_id}`;
  }
}

export function LessonsRegister({ canDeposit }: { canDeposit: boolean }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const { api } = useServices();
  const qc = useQueryClient();
  const deposit = useCan("memory.lessons_deposit", canDeposit);
  const [query, setQuery] = useState<LessonQuery>({ source: "", state: "standing", q: "" });
  const list = useQuery({
    queryKey: lessonKeys.list(query),
    queryFn: ({ signal }) => api.lessons(query, signal),
  });
  const save = useMutation({
    mutationFn: (e: { source: LessonSource; parent: string }) => api.depositLessons(e.source, e.parent),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: lessonKeys.all });
      void qc.invalidateQueries({ queryKey: ["memory"] });
    },
  });
  const rows = list.data ?? [];
  // One deposit button per record, on its first line.
  const firstOfRecord = new Set<string>();
  const seen = new Set<string>();
  for (const e of rows) {
    const key = `${e.source}:${e.parent_id}`;
    if (!seen.has(key)) {
      seen.add(key);
      firstOfRecord.add(`${e.source}:${e.id}`);
    }
  }
  return (
    <section className="lessons-register" aria-labelledby="lessons-register-title">
      <h2 id="lessons-register-title">{t("lessonsRegister.title")}</h2>
      <p className="muted">{t("lessonsRegister.intro")}</p>
      <div className="filters">
        <ListSearch feature="memory.search" value={query.q} onChange={(q) => setQuery((v) => ({ ...v, q }))} />
        <label className="field">
          <span>{t("lessonsRegister.source")}</span>
          <select
            value={query.source}
            onChange={(e) => setQuery((v) => ({ ...v, source: e.target.value as LessonSource | "" }))}
          >
            <option value="">{t("lessonsRegister.allSources")}</option>
            {LESSON_SOURCES.map((s) => (
              <option key={s} value={s}>
                {t(`lessonsRegister.sources.${s}`)}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>{t("lessonsRegister.state")}</span>
          <select
            value={query.state}
            onChange={(e) => setQuery((v) => ({ ...v, state: e.target.value as LessonQuery["state"] }))}
          >
            <option value="standing">{t("lessonsRegister.standing")}</option>
            <option value="all">{t("lessonsRegister.all")}</option>
          </select>
        </label>
        <ExportButtons label={t("lessonsRegister.title")} file={(format) => api.exportLessons(format, query)} />
      </div>
      {save.isError && <ErrorBox error={save.error} />}
      {list.isLoading && <Loading />}
      {list.isError && <ErrorBox error={list.error} onRetry={() => void list.refetch()} />}
      {list.data && rows.length === 0 && <p className="ops-empty">{t("lessonsRegister.none")}</p>}
      {rows.length > 0 && (
        <table className="table">
          <thead>
            <tr>
              <th scope="col">{t("lessonsRegister.col.source")}</th>
              <th scope="col">{t("lessonsRegister.col.text")}</th>
              <th scope="col">{t("lessonsRegister.col.follow")}</th>
              <th scope="col">{t("lessonsRegister.col.memory")}</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((e) => (
              <tr key={`${e.source}-${e.id}`}>
                <td>
                  {t(`lessonsRegister.sources.${e.source}`)}
                  <div className="cell-sub">
                    <Link to={recordLink(e)} dir="auto">
                      {e.parent_label}
                    </Link>
                  </div>
                </td>
                <td>
                  <strong>{t(`lessonsRegister.kind.${e.kind}`)}: </strong>
                  <span dir="auto">{e.text}</span>
                </td>
                <td>
                  {e.status ? t(`lessonsRegister.status.${e.status}`) : "—"}
                  {e.owner && (
                    <div className="cell-sub" dir="auto">
                      {e.owner}
                    </div>
                  )}
                  {e.due_on && (
                    <div className={e.overdue ? "cell-sub cell-sub--late" : "cell-sub"}>{fmt.date(e.due_on)}</div>
                  )}
                </td>
                <td>
                  {e.deposited_at && e.memory_id ? (
                    <Link to={`/memory/${e.memory_id}`}>{fmt.date(e.deposited_at)}</Link>
                  ) : (
                    <span className="muted">{t("lessonsRegister.notDeposited")}</span>
                  )}
                  {deposit && firstOfRecord.has(`${e.source}:${e.id}`) && (
                    <div>
                      <button
                        type="button"
                        className="btn btn--small"
                        data-feature="memory.lessons_deposit"
                        disabled={save.isPending}
                        onClick={() => save.mutate({ source: e.source, parent: e.parent_id })}
                      >
                        {t("lessonsRegister.deposit")}
                      </button>
                    </div>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
