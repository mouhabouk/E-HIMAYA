import { useId, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useServices } from "../../context/services";
import { errorMessageKey } from "../../lib/api";
import {
  BODIES_AUDIENCES,
  crisisKeys,
  type BodiesAudience,
  type Directive,
  type DirectiveStatus,
} from "../../lib/crisis";
import { liaisonKeys } from "../../lib/liaison";
import { useFormat } from "../../lib/hooks";

const TONE: Record<DirectiveStatus, string> = {
  issued: "navy",
  received: "sky",
  in_progress: "amber",
  done: "green",
  failed: "red",
};
const RECORDABLE: readonly DirectiveStatus[] = [
  "received",
  "in_progress",
  "done",
  "failed",
];

/** The active bodies of the contact system (one source: the contact system itself). */
export function useContactBodies(enabled = true) {
  const { api } = useServices();
  return useQuery({
    queryKey: liaisonKeys.bodies({}),
    queryFn: ({ signal }) => api.liaisonBodies({}, signal),
    enabled,
  });
}

export type TargetDraft = { body_id: string; sub_unit: string };

/** The form's part that says which bodies a directive reaches: none, all, or listed (each with a sub-unit). */
export function AudienceFields({
  audience,
  targets,
  onAudience,
  onTargets,
}: {
  audience: BodiesAudience;
  targets: TargetDraft[];
  onAudience: (a: BodiesAudience) => void;
  onTargets: (t: TargetDraft[]) => void;
}) {
  const { t } = useTranslation();
  const id = useId();
  const bodies = useContactBodies(audience === "listed");
  const chosen = new Set(targets.map((x) => x.body_id));
  const toggle = (bodyId: string) =>
    onTargets(
      chosen.has(bodyId)
        ? targets.filter((x) => x.body_id !== bodyId)
        : [...targets, { body_id: bodyId, sub_unit: "" }],
    );
  return (
    <>
      <fieldset className="segmented">
        <legend>{t("crisis.bodies.audience")}</legend>
        {BODIES_AUDIENCES.map((a) => (
          <label key={a}>
            <input
              type="radio"
              name={`${id}-aud`}
              checked={audience === a}
              onChange={() => onAudience(a)}
            />
            {t(`crisis.bodies.aud.${a}`)}
          </label>
        ))}
      </fieldset>
      {audience === "listed" && (
        <fieldset className="field">
          <legend>{t("crisis.bodies.pick")}</legend>
          {bodies.isPending && <p className="muted">{t("common.loading")}</p>}
          <ul className="plain-list">
            {(bodies.data ?? []).map((b) => (
              <li key={b.id}>
                <label>
                  <input
                    type="checkbox"
                    checked={chosen.has(b.id)}
                    onChange={() => toggle(b.id)}
                  />{" "}
                  {b.name}
                </label>
                {chosen.has(b.id) && (
                  <input
                    aria-label={t("crisis.bodies.subUnit", { name: b.name })}
                    placeholder={t("crisis.bodies.subUnitHint")}
                    value={
                      targets.find((x) => x.body_id === b.id)?.sub_unit ?? ""
                    }
                    onChange={(e) =>
                      onTargets(
                        targets.map((x) =>
                          x.body_id === b.id
                            ? { ...x, sub_unit: e.target.value }
                            : x,
                        ),
                      )
                    }
                  />
                )}
              </li>
            ))}
          </ul>
        </fieldset>
      )}
    </>
  );
}

/** The bodies a directive reaches and each one's receipt; the room records a contacted body's after its call. */
export function DirectiveTargets({ d }: { d: Directive }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const { api } = useServices();
  const qc = useQueryClient();
  const id = useId();
  const audience = d.bodies_audience ?? "none";
  const targets = d.targets ?? [];
  const all = useContactBodies(
    audience === "all" && Boolean(d.can_record_bodies),
  );
  const choices =
    audience === "all"
      ? (all.data ?? []).map((b) => ({ id: b.id, name: b.name }))
      : targets.map((x) => ({ id: x.body_id, name: x.body_name }));
  const [bodyId, setBodyId] = useState("");
  const [status, setStatus] = useState<DirectiveStatus>("received");
  const [reason, setReason] = useState("");
  const record = useMutation({
    mutationFn: () =>
      api.directiveBodyStatus(d.id, bodyId, status, reason.trim()),
    onSuccess: () => {
      setReason("");
      void qc.invalidateQueries({ queryKey: crisisKeys.all });
    },
  });
  if (audience === "none") return null;
  return (
    <div className="directive__bodies">
      <p className="muted">{t(`crisis.bodies.aud.${audience}`)}</p>
      {targets.length > 0 && (
        <ul className="plain-list">
          {targets.map((x) => (
            <li key={x.body_id}>
              <strong>{x.body_name}</strong>
              {x.sub_unit ? ` · ${x.sub_unit}` : ""}{" "}
              <span className={`pill tone-${TONE[x.status]}`}>
                {t(`crisis.directive.status.${x.status}`)}
              </span>{" "}
              <span className="pill tone-slate">
                {t(`crisis.bodies.mode.${x.body_mode}`)}
              </span>
              {x.updated_by_name && (
                <span className="muted">
                  {" "}
                  · {x.updated_by_name} · {fmt.dateTime(x.updated_at)}
                </span>
              )}
              {x.status_reason && (
                <span className="muted"> · {x.status_reason}</span>
              )}
            </li>
          ))}
        </ul>
      )}
      {d.can_record_bodies && (
        <div
          className="directive__actions"
          data-feature="axes.directive_bodies"
        >
          <label htmlFor={`${id}-b`} className="visually-hidden">
            {t("crisis.bodies.body")}
          </label>
          <select
            id={`${id}-b`}
            value={bodyId}
            onChange={(e) => setBodyId(e.target.value)}
          >
            <option value="">{t("crisis.bodies.body")}</option>
            {choices.map((b) => (
              <option key={b.id} value={b.id}>
                {b.name}
              </option>
            ))}
          </select>
          <label htmlFor={`${id}-s`} className="visually-hidden">
            {t("crisis.bodies.status")}
          </label>
          <select
            id={`${id}-s`}
            value={status}
            onChange={(e) => setStatus(e.target.value as DirectiveStatus)}
          >
            {RECORDABLE.map((s) => (
              <option key={s} value={s}>
                {t(`crisis.directive.status.${s}`)}
              </option>
            ))}
          </select>
          <input
            aria-label={t("crisis.directive.reasonLabel")}
            placeholder={t("crisis.directive.reasonLabel")}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
          />
          <button
            type="button"
            className="btn btn--small btn--primary"
            disabled={!bodyId || record.isPending}
            onClick={() => record.mutate()}
          >
            {t("crisis.bodies.record")}
          </button>
          {record.isError && (
            <p role="alert" className="field__error">
              {t(errorMessageKey(record.error))}
            </p>
          )}
        </div>
      )}
    </div>
  );
}

/** What one body is given on this axis, filtered by the server (for all, and its own): the room reads it on the phone. */
export function BodyDirectivesView({
  axisId,
  render,
}: {
  axisId: string;
  render: (d: Directive) => ReactNode;
}) {
  const { t } = useTranslation();
  const { api } = useServices();
  const id = useId();
  const [open, setOpen] = useState(false);
  const bodies = useContactBodies(open);
  const [bodyId, setBodyId] = useState("");
  const given = useQuery({
    queryKey: crisisKeys.bodyDirectives(bodyId, axisId),
    queryFn: ({ signal }) => api.bodyDirectives(bodyId, axisId, signal),
    enabled: Boolean(bodyId),
  });
  return (
    <section
      className="directive-body-view"
      data-feature="axes.body_view"
      aria-labelledby={`${id}-t`}
    >
      <h3 id={`${id}-t`}>
        <button
          type="button"
          className="btn btn--small btn--ghost"
          aria-expanded={open}
          onClick={() => setOpen((o) => !o)}
        >
          {t("crisis.bodies.view")}
        </button>
      </h3>
      {open && (
        <>
          <label htmlFor={`${id}-b`}>{t("crisis.bodies.body")}</label>
          <select
            id={`${id}-b`}
            value={bodyId}
            onChange={(e) => setBodyId(e.target.value)}
          >
            <option value="">{t("crisis.bodies.body")}</option>
            {(bodies.data ?? []).map((b) => (
              <option key={b.id} value={b.id}>
                {b.name}
              </option>
            ))}
          </select>
          {bodyId && given.data && given.data.items.length === 0 && (
            <p className="muted">{t("crisis.bodies.nothing")}</p>
          )}
          {given.data && given.data.items.length > 0 && (
            <ul className="directive-list">{given.data.items.map(render)}</ul>
          )}
        </>
      )}
    </section>
  );
}
