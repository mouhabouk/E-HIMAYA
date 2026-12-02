import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useLiveState, useSyncStatus } from "../context/live";
import { useFormat } from "../lib/hooks";
import type { SyncItem } from "../lib/sync";

const TOAST_MS = 8000;

/** Seconds since `at`, refreshed every 5 s (the badge never re-renders the page). */
function useAgo(at: number | null): number | null {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const id = window.setInterval(() => setNow(Date.now()), 5000);
    return () => window.clearInterval(id);
  }, []);
  return at === null ? null : Math.max(0, Math.round((now - at) / 1000));
}

/**
 * Data sync (Yamen 2026-11-17): «متزامن» while the live channel is open, «تحيين دوري» while the screen polls on the
 * administrator's period, with the time of the last change heard.
 */
export function SyncBadge() {
  const { t } = useTranslation();
  const fmt = useFormat();
  const live = useLiveState();
  const sync = useSyncStatus();
  const ago = useAgo(sync.lastAt);
  if (live === "idle") return null;
  const mode = live === "open" ? "live" : "poll";
  return (
    <span className={`sync-badge sync-badge--${mode}`} data-testid="sync-badge" title={t("sync.badge.help")}>
      <span aria-hidden="true">⟳</span> {t(`sync.badge.${mode}`)}
      {ago !== null && <span className="sync-badge__ago"> · {t("sync.badge.ago", { s: fmt.number(ago) })}</span>}
    </span>
  );
}

function names(items: readonly SyncItem[]): string[] {
  return [...new Set(items.map((i) => i.by).filter((b): b is string => Boolean(b)))].slice(0, 3);
}

/** The changes that just arrived: how many, of what, by whom; it goes away by itself. */
export function SyncToast() {
  const { t } = useTranslation();
  const fmt = useFormat();
  const sync = useSyncStatus();
  // The toast of the last batch, until it has been shown for TOAST_MS (the timer only re-renders).
  const [hiddenAt, setHiddenAt] = useState<number | null>(null);
  useEffect(() => {
    if (sync.lastAt === null) return;
    const at = sync.lastAt;
    const id = window.setTimeout(() => setHiddenAt(at), TOAST_MS);
    return () => window.clearTimeout(id);
  }, [sync.lastAt]);
  const shown = sync.lastAt !== null && sync.last.length > 0 && hiddenAt !== sync.lastAt ? { items: sync.last } : null;
  if (!shown) return null;
  const kinds = [...new Set(shown.items.map((i) => i.kind))];
  const who = names(shown.items);
  return (
    <section className="toasts toasts--sync" aria-label={t("sync.toast.region")}>
      <div className="toast toast--sync" role="status" data-testid="sync-toast">
        <p className="toast__title">
          <strong>{t("sync.toast.title", { n: fmt.number(shown.items.length) })}</strong>
        </p>
        <p>
          {kinds.map((k) => t(`sync.kind.${k}`, { defaultValue: k })).join(" · ")}
          {who.length > 0 && ` · ${t("sync.toast.by", { who: who.join("، ") })}`}
        </p>
      </div>
    </section>
  );
}
