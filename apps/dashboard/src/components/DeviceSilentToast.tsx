import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { useLiveEvents } from "../context/live";
import type { SilentDevice } from "../lib/live";
import { SimBadge } from "./crisis/CrisisBits";

/**
 * Report 21 (ب6): a sensor or a watch tower that stopped sending is told to the room at once, with the body that owns
 * it and its keeper on site to call (ب1). It stays on screen until dismissed.
 */
export function DeviceSilentToast() {
  const { t } = useTranslation();
  const [items, setItems] = useState<SilentDevice[]>([]);
  useLiveEvents((event) => {
    if (event.type !== "device.silent") return;
    setItems((list) =>
      [event.device, ...list.filter((x) => x.id !== event.device.id)].slice(
        0,
        3,
      ),
    );
  });
  if (items.length === 0) return null;
  const dismiss = (d: SilentDevice) =>
    setItems((list) => list.filter((x) => x !== d));
  return (
    <section
      className="toasts toasts--follow-up"
      aria-label={t("devices.silent.region")}
    >
      {items.map((d) => (
        <div key={d.id} className="toast toast--follow-up" role="status">
          <p className="toast__title">
            <strong>{t(`devices.silent.title.${d.kind}`)}</strong>{" "}
            {d.simulated && <SimBadge />}
          </p>
          <p dir="auto">
            {t("devices.silent.body", {
              code: d.code,
              name: d.name,
              since: d.since ? new Date(d.since).toLocaleString() : "—",
            })}
          </p>
          {(d.owner_body || d.keeper_name || d.keeper_phone) && (
            <p dir="auto">
              {d.owner_body &&
                t("devices.silent.owner", { body: d.owner_body })}{" "}
              {d.keeper_name &&
                t("devices.silent.keeper", { name: d.keeper_name })}{" "}
              {d.keeper_phone && (
                <a
                  href={`tel:${d.keeper_phone.replace(/[^0-9+]/g, "")}`}
                  dir="ltr"
                >
                  {d.keeper_phone}
                </a>
              )}
            </p>
          )}
          <div className="actions">
            <Link
              className="btn btn--small btn--primary"
              to={d.kind === "tower" ? "/towers" : "/sensors"}
              onClick={() => dismiss(d)}
            >
              {t(`devices.silent.open.${d.kind}`)}
            </Link>
            <button
              type="button"
              className="btn btn--small btn--ghost"
              onClick={() => dismiss(d)}
            >
              {t("notify.followUp.dismiss")}
            </button>
          </div>
        </div>
      ))}
    </section>
  );
}
