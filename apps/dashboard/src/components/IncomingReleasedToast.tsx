import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { useQueryClient } from "@tanstack/react-query";
import { useLiveEvents } from "../context/live";
import { opsKeys } from "../lib/opsApi";
import type { IncomingReleased } from "../lib/live";

/**
 * Report 15 (ح8): the room that sent a vehicle to another gouvernorat's incident is told at once when the lead room
 * ends its mission (the vehicle is on its way home, available again). It stays on screen until dismissed.
 */
export function IncomingReleasedToast() {
  const { t } = useTranslation();
  const qc = useQueryClient();
  const [items, setItems] = useState<IncomingReleased[]>([]);
  useLiveEvents((event) => {
    if (event.type !== "assignment.incoming_released") return;
    void qc.invalidateQueries({ queryKey: opsKeys.resourcesAll });
    setItems((list) =>
      [
        event.assignment,
        ...list.filter((x) => x.id !== event.assignment.id),
      ].slice(0, 3),
    );
  });
  if (items.length === 0) return null;
  const dismiss = (a: IncomingReleased) =>
    setItems((list) => list.filter((x) => x !== a));
  return (
    <section
      className="toasts toasts--follow-up"
      aria-label={t("ops.assignment.incomingToast.region")}
    >
      {items.map((a) => (
        <div key={a.id} className="toast toast--follow-up" role="status">
          <p className="toast__title">
            <strong>{t("ops.assignment.incomingToast.title")}</strong>
          </p>
          <p dir="auto">
            {t("ops.assignment.incomingToast.body", {
              resource: a.resource,
              unit: a.unit_name,
              incident: a.incident_title ?? "—",
              by: a.by,
            })}
            {a.note ? ` «${a.note}»` : ""}
          </p>
          <div className="actions">
            <Link
              className="btn btn--small btn--primary"
              to={`/incidents/${encodeURIComponent(a.incident_id)}`}
              onClick={() => dismiss(a)}
            >
              {t("ops.assignment.incomingToast.open")}
            </Link>
            <button
              type="button"
              className="btn btn--small btn--ghost"
              onClick={() => dismiss(a)}
            >
              {t("notify.followUp.dismiss")}
            </button>
          </div>
        </div>
      ))}
    </section>
  );
}
