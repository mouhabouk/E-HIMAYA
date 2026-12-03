import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useServices } from "../../context/services";
import { errorMessageKey } from "../../lib/api";
import {
  LESSON_KINDS,
  crisisKeys,
  type Axis,
  type AxisLesson,
  type AxisLessonKind,
  type AxisLessonPatch,
  type AxisLessonStatus,
} from "../../lib/crisis";
import { useCan } from "../../lib/features";
import { useFormat } from "../../lib/hooks";
import { ExportButtons } from "../ExportButtons";
import { ErrorBox, Loading } from "../Feedback";
import { Pill, type Tone } from "../Icon";
import { ListSearch } from "../ListSearch";

const TONE: Record<AxisLessonStatus, Tone> = { open: "navy", in_progress: "amber", done: "green", dropped: "slate" };
const EDITABLE = ["open", "in_progress", "done"] as const;

/**
 * After the crisis (0149): the lessons learned and recommendations of an axis, each with its owner, deadline, status
 * and proof, followed after the axis closes (they stay open on purpose) and deposited into the national memory draft
 * written at the closing. Search, add, edit and drop (never deleted: dropped with its reason) follow قاعدة الأزرار.
 */
export function AxisLessons({ axis }: { axis: Axis }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const [q, setQ] = useState("");
  const [dropped, setDropped] = useState(false);
  const canAdd = useCan("axes.lessons_add", axis.can_manage);
  const canEdit = useCan("axes.lessons_edit", axis.can_manage);
  const canDrop = useCan("axes.lessons_drop", axis.can_manage);
  const canDeposit = useCan("axes.lessons_deposit", axis.can_manage);
  const list = useQuery({
    queryKey: crisisKeys.lessons(axis.id, q.trim(), dropped),
    queryFn: ({ signal }) => api.axisLessons(axis.id, q.trim(), dropped, signal),
  });
  const refresh = () => void qc.invalidateQueries({ queryKey: ["crisis", "lessons", axis.id] });
  const deposit = useMutation({ mutationFn: () => api.depositAxisLessons(axis.id), onSuccess: refresh });
  const rows = list.data ?? [];
  return (
    <section className="axis-lessons" aria-label={t("crisis.lessons.title")}>
      <ListSearch feature="axes.search" value={q} onChange={setQ} />
      <div className="actions">
        <label className="chip-toggle">
          <input type="checkbox" checked={dropped} onChange={(e) => setDropped(e.target.checked)} />
          <span>{t("crisis.lessons.showDropped")}</span>
        </label>
        <ExportButtons
          label={t("crisis.lessons.export")}
          file={(format) => api.exportAxisLessons(axis.id, q.trim(), dropped, format)}
        />
      </div>
      {list.isLoading && <Loading />}
      {list.isError && <ErrorBox error={list.error} />}
      {list.isSuccess && rows.length === 0 && <p className="muted">{t("crisis.lessons.empty")}</p>}
      <ul className="plain-list">
        {rows.map((row) => (
          <LessonRow key={row.id} row={row} canEdit={canEdit} canDrop={canDrop} onChange={refresh} />
        ))}
      </ul>
      {canAdd && <AddLesson axisId={axis.id} onAdded={refresh} />}
      {axis.status === "closed" && canDeposit && (
        <div className="actions" data-feature="axes.lessons_deposit">
          <p className="muted">{t("crisis.lessons.depositHint")}</p>
          <button
            type="button"
            className="btn btn--small btn--primary"
            disabled={deposit.isPending || rows.length === 0}
            onClick={() => deposit.mutate()}
          >
            {t("crisis.lessons.deposit")}
          </button>
          {deposit.isSuccess && <p role="status">{t("crisis.lessons.deposited", { count: deposit.data.deposited })}</p>}
          {deposit.isError && <p className="field__error">{t(errorMessageKey(deposit.error))}</p>}
        </div>
      )}
    </section>
  );
}

function LessonRow({
  row,
  canEdit,
  canDrop,
  onChange,
}: {
  row: AxisLesson;
  canEdit: boolean;
  canDrop: boolean;
  onChange: () => void;
}) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const [editing, setEditing] = useState(false);
  const open = row.status !== "dropped";
  const { api } = useServices();
  const drop = useMutation({
    mutationFn: (reason: string) => api.dropAxisLesson(row.id, reason),
    onSuccess: onChange,
  });
  return (
    <li>
      <Pill tone={row.kind === "recommendation" ? "orange" : "teal"}>{t(`crisis.lessons.kind.${row.kind}`)}</Pill>{" "}
      <span dir="auto">{row.text}</span>
      <span className="muted">
        {" · "}
        {row.owner ?? "—"}
        {row.due_on && ` · ${fmt.date(row.due_on)}`}
        {" · "}
      </span>
      <Pill tone={TONE[row.status]}>{t(`crisis.lessons.status.${row.status}`)}</Pill>
      {row.overdue && (
        <>
          {" "}
          <Pill tone="red">{t("crisis.lessons.overdue")}</Pill>
        </>
      )}
      {row.deposited_at && <span className="muted">{` · ${t("crisis.lessons.depositedAt")} ${fmt.date(row.deposited_at)}`}</span>}
      {(row.proof || row.drop_reason) && (
        <p className="muted" dir="auto">
          {row.proof ? `${t("crisis.lessons.proof")}: ${row.proof}` : `${t("crisis.lessons.dropReason")}: ${row.drop_reason}`}
        </p>
      )}
      {open && !editing && (canEdit || canDrop) && (
        <span className="row-actions">
          {canEdit && (
            <button type="button" className="btn btn--small btn--ghost" data-feature="axes.lessons_edit" onClick={() => setEditing(true)}>
              {t("crisis.lessons.edit")}
            </button>
          )}
          {canDrop && (
            <button
              type="button"
              className="btn btn--small btn--ghost"
              data-feature="axes.lessons_drop"
              disabled={drop.isPending}
              onClick={() => {
                const reason = (window.prompt(t("crisis.lessons.dropReason")) ?? "").trim();
                if (reason) drop.mutate(reason);
              }}
            >
              {t("crisis.lessons.drop")}
            </button>
          )}
        </span>
      )}
      {drop.isError && <p className="field__error">{t(errorMessageKey(drop.error))}</p>}
      {editing && (
        <EditLesson
          row={row}
          onDone={() => {
            setEditing(false);
            onChange();
          }}
          onCancel={() => setEditing(false)}
        />
      )}
    </li>
  );
}

function EditLesson({ row, onDone, onCancel }: { row: AxisLesson; onDone: () => void; onCancel: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const id = useId();
  const [text, setText] = useState(row.text);
  const [owner, setOwner] = useState(row.owner ?? "");
  const [due, setDue] = useState(row.due_on ?? "");
  const [status, setStatus] = useState<(typeof EDITABLE)[number]>(row.status === "dropped" ? "open" : row.status);
  const [proof, setProof] = useState(row.proof ?? "");
  const [missingProof, setMissingProof] = useState(false);
  const save = useMutation({
    mutationFn: (body: AxisLessonPatch) => api.editAxisLesson(row.id, body),
    onSuccess: onDone,
  });
  return (
    <form
      className="form-grid"
      data-feature="axes.lessons_edit"
      onSubmit={(e) => {
        e.preventDefault();
        if (status === "done" && !proof.trim()) {
          setMissingProof(true);
          return;
        }
        save.mutate({
          text: text.trim(),
          owner: owner.trim() || null,
          due_on: due || null,
          status,
          proof: proof.trim() || null,
        });
      }}
    >
      <div className="field">
        <label htmlFor={`${id}-text`}>{t("crisis.lessons.text")}</label>
        <textarea id={`${id}-text`} dir="auto" rows={2} value={text} onChange={(e) => setText(e.target.value)} />
      </div>
      <div className="field">
        <label htmlFor={`${id}-owner`}>{t("crisis.lessons.owner")}</label>
        <input id={`${id}-owner`} dir="auto" value={owner} onChange={(e) => setOwner(e.target.value)} />
      </div>
      <div className="field">
        <label htmlFor={`${id}-due`}>{t("crisis.lessons.due")}</label>
        <input id={`${id}-due`} type="date" value={due} onChange={(e) => setDue(e.target.value)} />
      </div>
      <fieldset className="chips">
        <legend>{t("crisis.lessons.statusLabel")}</legend>
        {EDITABLE.map((s) => (
          <label key={s} className="chip-toggle">
            <input type="radio" name={`${id}-s`} checked={status === s} onChange={() => setStatus(s)} />
            <span>{t(`crisis.lessons.status.${s}`)}</span>
          </label>
        ))}
      </fieldset>
      <div className="field">
        <label htmlFor={`${id}-proof`}>{t("crisis.lessons.proof")}</label>
        <input id={`${id}-proof`} dir="auto" value={proof} onChange={(e) => setProof(e.target.value)} />
        {missingProof && <p className="field__error">{t("crisis.lessons.proofRequired")}</p>}
      </div>
      <div className="actions">
        <button type="submit" className="btn btn--small btn--primary" disabled={save.isPending}>
          {t("crisis.lessons.save")}
        </button>
        <button type="button" className="btn btn--small btn--ghost" onClick={onCancel}>
          {t("crisis.lessons.cancel")}
        </button>
      </div>
      {save.isError && <p className="field__error">{t(errorMessageKey(save.error))}</p>}
    </form>
  );
}

function AddLesson({ axisId, onAdded }: { axisId: string; onAdded: () => void }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const id = useId();
  const [kind, setKind] = useState<AxisLessonKind>("lesson");
  const [text, setText] = useState("");
  const [owner, setOwner] = useState("");
  const [due, setDue] = useState("");
  const add = useMutation({
    mutationFn: () =>
      api.addAxisLesson(axisId, { kind, text: text.trim(), owner: owner.trim() || null, due_on: due || null }),
    onSuccess: () => {
      setText("");
      setOwner("");
      setDue("");
      onAdded();
    },
  });
  return (
    <form
      className="form-grid"
      data-feature="axes.lessons_add"
      onSubmit={(e) => {
        e.preventDefault();
        if (text.trim().length >= 5) add.mutate();
      }}
    >
      <fieldset className="chips">
        <legend>{t("crisis.lessons.kindLabel")}</legend>
        {LESSON_KINDS.map((k) => (
          <label key={k} className="chip-toggle">
            <input type="radio" name={`${id}-k`} checked={kind === k} onChange={() => setKind(k)} />
            <span>{t(`crisis.lessons.kind.${k}`)}</span>
          </label>
        ))}
      </fieldset>
      <div className="field">
        <label htmlFor={`${id}-text`}>{t("crisis.lessons.text")}</label>
        <textarea id={`${id}-text`} dir="auto" rows={2} value={text} onChange={(e) => setText(e.target.value)} />
      </div>
      <div className="field">
        <label htmlFor={`${id}-owner`}>{t("crisis.lessons.owner")}</label>
        <input id={`${id}-owner`} dir="auto" value={owner} onChange={(e) => setOwner(e.target.value)} />
      </div>
      <div className="field">
        <label htmlFor={`${id}-due`}>{t("crisis.lessons.due")}</label>
        <input id={`${id}-due`} type="date" value={due} onChange={(e) => setDue(e.target.value)} />
      </div>
      <div className="actions">
        <button type="submit" className="btn btn--small btn--primary" disabled={add.isPending}>
          {t("crisis.lessons.add")}
        </button>
      </div>
      {add.isError && <p className="field__error">{t(errorMessageKey(add.error))}</p>}
    </form>
  );
}
