import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { useServices } from "../context/services";
import { errorMessageKey } from "../lib/api";
import { useCan } from "../lib/features";
import { useFormat } from "../lib/hooks";
import { toLocalInput } from "../lib/messageForm";
import { opsKeys } from "../lib/opsApi";
import { SEVERITIES, type Message, type Severity } from "../lib/opsTypes";
import { ExportButtons } from "./ExportButtons";
import { ErrorBox, Loading } from "./Feedback";

/**
 * Report 19 (إ4): update a published alert (its text, instruction, severity or expiry) with the reason; the server keeps
 * the version it replaces, tells the phones again and sends a CAP «Update». The area and the hazard stay: another area is
 * another alert. Held by the catalogue key «notifications.revise».
 */
export function AlertRevise({ message }: { message: Message }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const base = useId();
  const allowed = useCan("notifications.revise", true);
  const [open, setOpen] = useState(false);
  const [titleAr, setTitleAr] = useState(message.title.ar);
  const [bodyAr, setBodyAr] = useState(message.body.ar);
  const [instructionAr, setInstructionAr] = useState(
    message.instruction?.ar ?? "",
  );
  const [severity, setSeverity] = useState<Severity>(
    message.severity ?? "high",
  );
  const [expires, setExpires] = useState(
    message.expires_at ? toLocalInput(new Date(message.expires_at)) : "",
  );
  const [reason, setReason] = useState("");
  const revise = useMutation({
    mutationFn: () =>
      api.reviseMessage(message.id, {
        // The other languages follow the Arabic text when it changed (they are written again by the editor).
        title: {
          ar: titleAr.trim(),
          fr: titleAr.trim() === message.title.ar ? message.title.fr : "",
          en: titleAr.trim() === message.title.ar ? message.title.en : "",
        },
        body: {
          ar: bodyAr.trim(),
          fr: bodyAr.trim() === message.body.ar ? message.body.fr : "",
          en: bodyAr.trim() === message.body.ar ? message.body.en : "",
        },
        instruction: {
          ar: instructionAr.trim(),
          ...(instructionAr.trim() === (message.instruction?.ar ?? "")
            ? {
                fr: message.instruction?.fr ?? "",
                en: message.instruction?.en ?? "",
              }
            : {}),
        },
        severity,
        expires_at: new Date(expires).toISOString(),
        reason: reason.trim(),
        version: message.version,
      }),
    onSuccess: (m) => {
      qc.setQueryData(opsKeys.message(m.id), m);
      void qc.invalidateQueries({ queryKey: opsKeys.messagesAll });
      void qc.invalidateQueries({ queryKey: opsKeys.activeAlerts });
      void qc.invalidateQueries({ queryKey: opsKeys.revisions(m.id) });
      setOpen(false);
      setReason("");
    },
  });
  if (!allowed || message.kind !== "alert" || message.status !== "published")
    return null;
  const valid =
    titleAr.trim().length > 0 &&
    bodyAr.trim().length > 0 &&
    reason.trim().length >= 5 &&
    Boolean(expires) &&
    !Number.isNaN(new Date(expires).getTime());
  return (
    <section className="card" aria-labelledby={`${base}-h`}>
      <h2 id={`${base}-h`}>{t("notify.revise.title")}</h2>
      <p className="muted">{t("notify.revise.help")}</p>
      {!open ? (
        <button type="button" className="btn" onClick={() => setOpen(true)}>
          {t("notify.revise.open")}
        </button>
      ) : (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (valid) revise.mutate();
          }}
        >
          <div className="field">
            <label htmlFor={`${base}-title`}>
              {t("notify.revise.headline")}
            </label>
            <input
              id={`${base}-title`}
              value={titleAr}
              maxLength={120}
              onChange={(e) => setTitleAr(e.target.value)}
              dir="auto"
            />
          </div>
          <div className="field">
            <label htmlFor={`${base}-body`}>{t("notify.revise.text")}</label>
            <textarea
              id={`${base}-body`}
              value={bodyAr}
              maxLength={1000}
              rows={3}
              onChange={(e) => setBodyAr(e.target.value)}
              dir="auto"
            />
          </div>
          <div className="field">
            <label htmlFor={`${base}-ins`}>
              {t("notify.revise.instruction")}
            </label>
            <textarea
              id={`${base}-ins`}
              value={instructionAr}
              maxLength={500}
              rows={2}
              onChange={(e) => setInstructionAr(e.target.value)}
              dir="auto"
            />
          </div>
          <div className="field">
            <label htmlFor={`${base}-sev`}>{t("notify.fields.severity")}</label>
            <select
              id={`${base}-sev`}
              value={severity}
              onChange={(e) => setSeverity(e.target.value as Severity)}
            >
              {SEVERITIES.map((s) => (
                <option key={s} value={s}>
                  {t(`notify.severity.${s}`)}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor={`${base}-exp`}>
              {t("notify.fields.expiresAt")}
            </label>
            <input
              id={`${base}-exp`}
              type="datetime-local"
              value={expires}
              onChange={(e) => setExpires(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor={`${base}-reason`}>
              {t("notify.revise.reason")} <span className="required">*</span>
            </label>
            <input
              id={`${base}-reason`}
              value={reason}
              maxLength={500}
              onChange={(e) => setReason(e.target.value)}
              dir="auto"
            />
          </div>
          {revise.isError && (
            <p className="alert alert--error" role="alert">
              {t(errorMessageKey(revise.error))}
            </p>
          )}
          <div className="actions">
            <button
              type="button"
              className="btn"
              onClick={() => setOpen(false)}
            >
              {t("common.cancel")}
            </button>
            <button
              type="submit"
              className="btn btn--primary"
              disabled={!valid || revise.isPending}
            >
              {t("notify.revise.submit")}
            </button>
          </div>
        </form>
      )}
    </section>
  );
}

/** Report 19 (إ4): the versions an update of the alert replaced, oldest first, exported in the three formats. */
export function AlertRevisions({ message }: { message: Message }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const base = useId();
  const allowed = useCan("notifications.revisions", true);
  const versions = useQuery({
    queryKey: opsKeys.revisions(message.id),
    queryFn: ({ signal }) => api.messageRevisions(message.id, signal),
    enabled: allowed && message.kind === "alert" && message.status !== "draft",
  });
  if (!allowed || message.kind !== "alert" || message.status === "draft")
    return null;
  if (versions.data && versions.data.length === 0) return null;
  return (
    <section className="card" aria-labelledby={`${base}-h`}>
      <h2 id={`${base}-h`}>{t("notify.revise.versions")}</h2>
      <div className="actions">
        <ExportButtons
          label={t("notify.revise.versions")}
          disabled={!versions.data?.length}
          file={(format) => api.exportRevisions(message.id, format)}
        />
      </div>
      {versions.isPending && <Loading />}
      {versions.isError && (
        <ErrorBox
          error={versions.error}
          onRetry={() => void versions.refetch()}
        />
      )}
      {versions.data && (
        <div className="table-wrap">
          <table className="table">
            <caption className="visually-hidden">
              {t("notify.revise.versions")}
            </caption>
            <thead>
              <tr>
                <th scope="col">{t("notify.revise.version")}</th>
                <th scope="col">{t("notify.revise.headline")}</th>
                <th scope="col">{t("notify.fields.severity")}</th>
                <th scope="col">{t("notify.fields.expiresAt")}</th>
                <th scope="col">{t("notify.revise.reason")}</th>
                <th scope="col">{t("notify.revise.by")}</th>
              </tr>
            </thead>
            <tbody>
              {versions.data.map((v) => (
                <tr key={v.id}>
                  <th scope="row">{fmt.number(v.version)}</th>
                  <td dir="auto">{v.title.ar ?? "—"}</td>
                  <td>
                    <span className={`chip chip--severity-${v.severity}`}>
                      {t(`notify.severity.${v.severity}`)}
                    </span>
                  </td>
                  <td>{fmt.dateTime(v.expires_at)}</td>
                  <td dir="auto">{v.reason}</td>
                  <td>
                    {v.revised_by_name ?? "—"} · {fmt.dateTime(v.revised_at)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
