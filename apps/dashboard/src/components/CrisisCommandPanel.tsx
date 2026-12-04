// covers: crisis management, first step (Yamen 2026-12-02) on the incident page: the national crisis the head of the
// central room activates on the intervention (reference and date of the leadership's instructions), and the
// instructions a committee or a body gave the room, written down by the room agent with their source, channel, time
// and read-back. Four buttons (search, edit, add, archive) and the three export formats; an archived instruction and
// an ended crisis are closed for every surface.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState, type SyntheticEvent } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { useServices } from "../context/services";
import { errorMessageKey } from "../lib/api";
import {
  CHANNELS,
  SOURCE_KINDS,
  crisisCommandKeys,
  type Instruction,
  type InstructionInput,
} from "../lib/crisisCommand";
import { useCan } from "../lib/features";
import { useFormat } from "../lib/hooks";
import type { IncidentDetail } from "../lib/types";
import { ExportButtons } from "./ExportButtons";
import { ErrorBox, Loading } from "./Feedback";
import { Pill } from "./Icon";
import { ListSearch } from "./ListSearch";

/** `datetime-local` value of now, in local time. */
function localNow(): string {
  const d = new Date();
  d.setMinutes(d.getMinutes() - d.getTimezoneOffset());
  return d.toISOString().slice(0, 16);
}

function toLocal(iso: string): string {
  const d = new Date(iso);
  d.setMinutes(d.getMinutes() - d.getTimezoneOffset());
  return d.toISOString().slice(0, 16);
}

const EMPTY: InstructionInput = {
  source_kind: "regional_committee",
  source_name: null,
  given_by: "",
  channel: "phone",
  received_at: "",
  body: "",
  read_back: false,
};

function InstructionForm({
  initial,
  busy,
  error,
  onSave,
  onCancel,
}: {
  initial: InstructionInput;
  busy: boolean;
  error: unknown;
  onSave: (value: InstructionInput) => void;
  onCancel: () => void;
}) {
  const { t } = useTranslation();
  const id = useId();
  const [v, setV] = useState<InstructionInput>({
    ...initial,
    received_at: initial.received_at ? toLocal(initial.received_at) : localNow(),
  });
  // Self-audit item 3: written down from a directive already in the register, it stays one directive. The register is
  // read by the accounts that hold it; without it the choice is not offered and the instruction stands on its own.
  const { api } = useServices();
  const register = useQuery({
    queryKey: crisisCommandKeys.register("standing", "", null),
    queryFn: ({ signal }) => api.directiveRegister("standing", "", null, signal),
    retry: false,
  });
  const linkable = (register.data ?? []).filter((e) => e.source !== "recorded");
  const linked = v.directive_id ?? v.committee_directive_id ?? "";
  const pick = (value: string) => {
    const entry = linkable.find((e) => e.id === value);
    setV({
      ...v,
      directive_id: entry?.source === "axis" ? entry.id : null,
      committee_directive_id: entry?.source === "committee" ? entry.id : null,
      body: entry && !v.body ? entry.body : v.body,
    });
  };
  const submit = (e: SyntheticEvent) => {
    e.preventDefault();
    onSave({ ...v, received_at: new Date(v.received_at).toISOString(), source_name: v.source_name?.trim() || null });
  };
  return (
    <form className="stack" onSubmit={submit}>
      <div className="field">
        <span className="field__label">{t("crisisCommand.instructions.source")}</span>
        <div className="chips" role="group" aria-label={t("crisisCommand.instructions.source")}>
          {SOURCE_KINDS.map((k) => (
            <button
              key={k}
              type="button"
              className={`chip${v.source_kind === k ? " chip--on" : ""}`}
              aria-pressed={v.source_kind === k}
              onClick={() => setV({ ...v, source_kind: k })}
            >
              {t(`crisisCommand.source.${k}`)}
            </button>
          ))}
        </div>
      </div>
      <div className="field">
        <label htmlFor={`${id}-name`}>{t("crisisCommand.instructions.sourceName")}</label>
        <input
          id={`${id}-name`}
          dir="auto"
          maxLength={200}
          value={v.source_name ?? ""}
          onChange={(e) => setV({ ...v, source_name: e.target.value })}
        />
      </div>
      <div className="field">
        <label htmlFor={`${id}-by`} className="required">
          {t("crisisCommand.instructions.givenBy")}
        </label>
        <input
          id={`${id}-by`}
          dir="auto"
          required
          minLength={2}
          maxLength={200}
          value={v.given_by}
          onChange={(e) => setV({ ...v, given_by: e.target.value })}
        />
      </div>
      <div className="field">
        <span className="field__label">{t("crisisCommand.instructions.channel")}</span>
        <div className="segmented" role="group" aria-label={t("crisisCommand.instructions.channel")}>
          {CHANNELS.map((c) => (
            <button
              key={c}
              type="button"
              className={v.channel === c ? "is-on" : ""}
              aria-pressed={v.channel === c}
              onClick={() => setV({ ...v, channel: c })}
            >
              {t(`crisisCommand.channel.${c}`)}
            </button>
          ))}
        </div>
      </div>
      <div className="field">
        <label htmlFor={`${id}-at`} className="required">
          {t("crisisCommand.instructions.receivedAt")}
        </label>
        <input
          id={`${id}-at`}
          type="datetime-local"
          required
          max={localNow()}
          value={v.received_at}
          onChange={(e) => setV({ ...v, received_at: e.target.value })}
        />
      </div>
      <div className="field">
        <label htmlFor={`${id}-body`} className="required">
          {t("crisisCommand.instructions.body")}
        </label>
        <textarea
          id={`${id}-body`}
          dir="auto"
          required
          minLength={2}
          maxLength={4000}
          rows={3}
          value={v.body}
          onChange={(e) => setV({ ...v, body: e.target.value })}
        />
      </div>
      {linkable.length > 0 && (
        <div className="field">
          <label htmlFor={`${id}-dir`}>{t("directiveRegister.recordedFrom")}</label>
          <select id={`${id}-dir`} value={linked} onChange={(e) => pick(e.target.value)}>
            <option value="">{t("directiveRegister.noneLinked")}</option>
            {linkable.map((e) => (
              <option key={e.id} value={e.id}>
                {(e.reference ? `${e.reference} · ` : "") + (e.title ?? e.body).slice(0, 80)}
              </option>
            ))}
          </select>
        </div>
      )}
      <label className="checkbox" htmlFor={`${id}-rb`}>
        <input
          id={`${id}-rb`}
          type="checkbox"
          checked={v.read_back}
          onChange={(e) => setV({ ...v, read_back: e.target.checked })}
        />{" "}
        {t("crisisCommand.instructions.readBack")}
      </label>
      {error != null && <p className="alert alert--error">{t(errorMessageKey(error))}</p>}
      <div className="row">
        <button type="submit" className="btn btn--primary" disabled={busy}>
          {t("crisisCommand.save")}
        </button>
        <button type="button" className="btn btn--ghost" onClick={onCancel}>
          {t("common.cancel")}
        </button>
      </div>
    </form>
  );
}

function ActivationBox({ incident }: { incident: IncidentDetail }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const { api } = useServices();
  const client = useQueryClient();
  const id = useId();
  const key = crisisCommandKeys.command(incident.id);
  const q = useQuery({ queryKey: key, queryFn: ({ signal }) => api.nationalCrisis(incident.id, signal) });
  const [open, setOpen] = useState(false);
  const [reference, setReference] = useState("");
  const [refDate, setRefDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [note, setNote] = useState("");
  const [reason, setReason] = useState("");
  const done = (data: unknown) => {
    client.setQueryData(key, data);
    void client.invalidateQueries({ queryKey: crisisCommandKeys.all });
    setOpen(false);
  };
  const activate = useMutation({
    mutationFn: () =>
      api.activateNationalCrisis(incident.id, { reference: reference.trim(), reference_date: refDate, note: note.trim() || null }),
    onSuccess: done,
  });
  const end = useMutation({ mutationFn: () => api.endNationalCrisis(incident.id, reason.trim()), onSuccess: done });

  if (q.isPending) return <Loading />;
  if (q.isError) return <ErrorBox error={q.error} onRetry={() => void q.refetch()} />;
  const { active, can_activate: can } = q.data;
  return (
    <div className="stack">
      {active ? (
        <p className="alert alert--error" role="status">
          <Pill tone="red">{t("crisisCommand.national")}</Pill>{" "}
          {t("crisisCommand.activeSince", {
            at: fmt.dateTime(active.activated_at),
            reference: active.reference,
            who: active.activated_by ?? "—",
          })}
          {/* Self-audit item 2: the national crisis is its national axis. */}
          {active.axis_id && (
            <>
              {" · "}
              <Link to={`/axes/${active.axis_id}`}>{t("crisisCommand.axis", { number: active.axis_number ?? "" })}</Link>
            </>
          )}
        </p>
      ) : (
        <p className="muted">{t("crisisCommand.notActive")}</p>
      )}
      {can && incident.status === "open" && !open && (
        <div className="row">
          <button
            type="button"
            className={`btn btn--small ${active ? "btn--ghost" : "btn--danger"}`}
            data-feature="incidents.crisis_activate"
            onClick={() => setOpen(true)}
          >
            {t(active ? "crisisCommand.end" : "crisisCommand.activate")}
          </button>
        </div>
      )}
      {open && !active && (
        <form
          className="stack"
          onSubmit={(e) => {
            e.preventDefault();
            activate.mutate();
          }}
        >
          <div className="field">
            <label htmlFor={`${id}-ref`} className="required">
              {t("crisisCommand.reference")}
            </label>
            <input
              id={`${id}-ref`}
              dir="auto"
              required
              minLength={2}
              maxLength={200}
              value={reference}
              onChange={(e) => setReference(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor={`${id}-date`} className="required">
              {t("crisisCommand.referenceDate")}
            </label>
            <input id={`${id}-date`} type="date" required value={refDate} onChange={(e) => setRefDate(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor={`${id}-note`}>{t("crisisCommand.note")}</label>
            <textarea id={`${id}-note`} dir="auto" rows={2} maxLength={1000} value={note} onChange={(e) => setNote(e.target.value)} />
          </div>
          <p className="muted">{t("crisisCommand.activateHelp")}</p>
          {activate.isError && <p className="alert alert--error">{t(errorMessageKey(activate.error))}</p>}
          <div className="row">
            <button type="submit" className="btn btn--danger" disabled={activate.isPending}>
              {t("crisisCommand.activateConfirm")}
            </button>
            <button type="button" className="btn btn--ghost" onClick={() => setOpen(false)}>
              {t("common.cancel")}
            </button>
          </div>
        </form>
      )}
      {open && active && (
        <form
          className="stack"
          onSubmit={(e) => {
            e.preventDefault();
            end.mutate();
          }}
        >
          <div className="field">
            <label htmlFor={`${id}-reason`} className="required">
              {t("crisisCommand.endReason")}
            </label>
            <input
              id={`${id}-reason`}
              dir="auto"
              required
              minLength={2}
              maxLength={500}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
            />
          </div>
          {end.isError && <p className="alert alert--error">{t(errorMessageKey(end.error))}</p>}
          <div className="row">
            <button type="submit" className="btn btn--danger" disabled={end.isPending}>
              {t("crisisCommand.end")}
            </button>
            <button type="button" className="btn btn--ghost" onClick={() => setOpen(false)}>
              {t("common.cancel")}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}

function InstructionRow({
  row,
  canWrite,
  onEdit,
}: {
  row: Instruction;
  canWrite: boolean;
  onEdit: (row: Instruction) => void;
}) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const { api } = useServices();
  const client = useQueryClient();
  const archive = useMutation({
    mutationFn: (reason: string) => api.archiveInstruction(row.id, reason),
    onSuccess: () => void client.invalidateQueries({ queryKey: crisisCommandKeys.all }),
  });
  const archived = row.state === "archived";
  return (
    <li className="card card--flat">
      <div className="row row--between">
        <strong>
          {t(`crisisCommand.source.${row.source_kind}`)}
          {row.source_name ? ` · ${row.source_name}` : ""}
        </strong>
        <span className="muted">{fmt.dateTime(row.received_at)}</span>
      </div>
      <p dir="auto">{row.body}</p>
      <p className="muted">
        {t("crisisCommand.instructions.line", {
          by: row.given_by,
          channel: t(`crisisCommand.channel.${row.channel}`),
          recorder: row.recorded_by ?? "—",
        })}{" "}
        <Pill tone={row.read_back ? "green" : "amber"}>
          {t(row.read_back ? "crisisCommand.instructions.readBackYes" : "crisisCommand.instructions.readBackNo")}
        </Pill>{" "}
        {archived && <Pill tone="slate">{t("crisisCommand.instructions.archived")}</Pill>}
      </p>
      {archive.isError && <p className="alert alert--error">{t(errorMessageKey(archive.error))}</p>}
      {canWrite && !archived && (
        <div className="row">
          <button
            type="button"
            className="btn btn--small"
            data-feature="incidents.instructions_edit"
            onClick={() => onEdit(row)}
          >
            {t("crisisCommand.edit")}
          </button>
          <button
            type="button"
            className="btn btn--small btn--ghost"
            data-feature="incidents.instructions_archive"
            disabled={archive.isPending}
            onClick={() => {
              const reason = window.prompt(t("crisisCommand.instructions.archiveReason"));
              if (reason && reason.trim().length >= 2) archive.mutate(reason.trim());
            }}
          >
            {t("archiving.action")}
          </button>
        </div>
      )}
    </li>
  );
}

export function CrisisCommandPanel({ incident, canWrite }: { incident: IncidentDetail; canWrite: boolean }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const client = useQueryClient();
  const canList = useCan("incidents.instructions", true);
  const [q, setQ] = useState("");
  const [archived, setArchived] = useState(false);
  const [editing, setEditing] = useState<Instruction | "new" | null>(null);
  const list = useQuery({
    queryKey: crisisCommandKeys.instructions(incident.id, q, archived),
    queryFn: ({ signal }) => api.incomingInstructions(incident.id, q, archived, signal),
    enabled: canList,
  });
  const save = useMutation({
    mutationFn: (value: InstructionInput) =>
      editing && editing !== "new" ? api.updateInstruction(editing.id, value) : api.addInstruction(incident.id, value),
    onSuccess: () => {
      setEditing(null);
      void client.invalidateQueries({ queryKey: crisisCommandKeys.all });
    },
  });
  const open = incident.status === "open";
  return (
    <section className="card" aria-labelledby={`cc-${incident.id}`}>
      <div className="card__head">
        <h2 id={`cc-${incident.id}`}>{t("crisisCommand.title")}</h2>
        {canWrite && open && editing == null && (
          <button
            type="button"
            className="btn btn--primary btn--small"
            data-feature="incidents.instructions_add"
            onClick={() => {
              save.reset();
              setEditing("new");
            }}
          >
            {t("crisisCommand.instructions.add")}
          </button>
        )}
      </div>
      <ActivationBox incident={incident} />
      {canList && (
        <>
          <h3>{t("crisisCommand.instructions.title")}</h3>
          <p className="muted">{t("crisisCommand.instructions.intro")}</p>
          <ListSearch feature="incidents.instructions" value={q} onChange={setQ} />
          <label className="checkbox">
            <input type="checkbox" checked={archived} onChange={(e) => setArchived(e.target.checked)} />{" "}
            {t("crisisCommand.instructions.showArchived")}
          </label>
          {editing != null && (
            <InstructionForm
              key={editing === "new" ? "new" : editing.id}
              initial={editing === "new" ? EMPTY : editing}
              busy={save.isPending}
              error={save.isError ? save.error : null}
              onSave={(v) => save.mutate(v)}
              onCancel={() => setEditing(null)}
            />
          )}
          {list.isPending ? (
            <Loading />
          ) : list.isError ? (
            <ErrorBox error={list.error} onRetry={() => void list.refetch()} />
          ) : list.data.length === 0 ? (
            <p className="muted">{t("crisisCommand.instructions.empty")}</p>
          ) : (
            <ul className="stack list-plain">
              {list.data.map((row) => (
                <InstructionRow key={row.id} row={row} canWrite={canWrite && open} onEdit={setEditing} />
              ))}
            </ul>
          )}
          <ExportButtons
            label={t("crisisCommand.instructions.title")}
            file={(format) => api.exportInstructions(incident.id, format, q, archived)}
          />
        </>
      )}
    </section>
  );
}
