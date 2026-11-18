import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { useServices } from "../context/services";
import { useFormat } from "../lib/hooks";
import { syncKeys } from "../lib/sync";

/**
 * Data sync (Yamen 2026-11-17): who updated this card and when, read from the traceability the platform keeps (the
 * action log for a place of a layer, the change journal for the rest). Refreshed by every change of the card.
 */
export function SyncHistory({ kind, id, limit = 5 }: { kind: string; id: string; limit?: number }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const { api } = useServices();
  const q = useQuery({
    queryKey: syncKeys.history(kind, id),
    queryFn: ({ signal }) => api.syncHistory(kind, id, signal),
    retry: false,
  });
  // Hidden by the administrator (the axis) or not readable: the card stays as it was.
  if (q.isError || !q.data || q.data.length === 0) return null;
  return (
    <section className="sync-history" data-testid="sync-history">
      <h3 className="sync-history__title">{t("sync.history.title")}</h3>
      <ol className="sync-history__list">
        {q.data.slice(0, limit).map((h, i) => (
          <li key={`${h.at}-${i}`}>
            <span className={`sync-history__dot sync-history__dot--${h.op}`} aria-hidden="true" />
            <div>
              <strong>{h.by ?? t("sync.history.system")}</strong> · {fmt.dateTime(h.at)}
              <div className="muted">
                {t(`sync.op.${h.op}`, { defaultValue: h.op })}
                {h.fields.length > 0 && ` · ${h.fields.join("، ")}`}
              </div>
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}
