import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useServices } from "../context/services";
import { auditorKeys, type InboxNote } from "../lib/auditor";
import { useCan } from "../lib/features";
import { useFormat } from "../lib/hooks";
import { ErrorBox } from "./Feedback";

/**
 * AU1: the auditor's notes and recommendations sent to the caller, inside «المراسلات». The text shows once the note is
 * opened, and that first opening is the receipt the auditor sees with its date and time. Nothing shows when no note
 * was ever sent to the caller.
 */
export function AuditorInbox() {
  const { t } = useTranslation();
  const { api } = useServices();
  const fmt = useFormat();
  const qc = useQueryClient();
  const shown = useCan("dispatches.auditor_notes", true);
  const [open, setOpen] = useState<Record<string, InboxNote>>({});
  const q = useQuery({
    queryKey: auditorKeys.inbox,
    queryFn: ({ signal }) => api.auditorInbox(signal),
    enabled: shown,
    refetchInterval: 60_000,
  });
  const opener = useMutation({
    mutationFn: (id: string) => api.openAuditorNote(id),
    onSuccess: (note) => {
      setOpen((o) => ({ ...o, [note.id]: note }));
      void qc.invalidateQueries({ queryKey: auditorKeys.inbox });
    },
  });
  if (!shown || !q.data || q.data.items.length === 0) return null;
  return (
    <section className="card auditor-inbox" aria-labelledby="auditor-inbox-title">
      <h2 id="auditor-inbox-title">
        {t("auditor.inbox.title")}
        {q.data.unopened > 0 && <span className="pill tone-amber"> {t("auditor.inbox.unopened", { n: q.data.unopened })}</span>}
      </h2>
      <ul className="auditor-inbox__list" role="list">
        {q.data.items.map((n) => {
          const shownNote = open[n.id] ?? (n.opened_at ? n : null);
          return (
            <li key={n.id} className={n.opened_at ? "" : "is-unopened"}>
              <div className="auditor-note__head">
                <span className={`pill tone-${n.kind === "recommendation" ? "purple" : "navy"}`}>{t(`auditor.kind.${n.kind}`)}</span>
                <b>{n.subject}</b>
                <span className="muted">
                  {fmt.dateTime(n.delivered_at)} · {n.created_by_name ?? t("auditor.inbox.auditor")}
                </span>
              </div>
              {shownNote && open[n.id] ? (
                <p className="auditor-note__body">{shownNote.body}</p>
              ) : (
                <button type="button" className="btn btn--small" disabled={opener.isPending} onClick={() => opener.mutate(n.id)}>
                  {n.opened_at ? t("auditor.inbox.reopen") : t("auditor.inbox.open")}
                </button>
              )}
            </li>
          );
        })}
      </ul>
      {opener.isError && <ErrorBox error={opener.error} />}
      <p className="muted small">{t("auditor.inbox.receipt")}</p>
    </section>
  );
}
