import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "../context/auth";
import { useServices } from "../context/services";
import { NEW_ALERT_PATH, prefillFromNeighbours } from "../lib/alertPrefill";
import { useCan } from "../lib/features";
import { useFormat } from "../lib/hooks";
import { canDraftMessage } from "../lib/roles";
import { orgKindLabel } from "./OrgBits";
import { MutationError } from "./IncidentDecision";

const RADII = [500, 1000, 2000, 3000] as const;

/**
 * Report 18 (م5): from the card of an institution (a fire it reported, its camera's pre-alert), the room sees the
 * institutions around it and opens the alert form prefilled for them. Nothing is sent before the editor publishes.
 */
export function NeighboursAlert({ orgId }: { orgId: string }) {
  const { t } = useTranslation();
  const fmt = useFormat();
  const navigate = useNavigate();
  const { api } = useServices();
  const { user } = useAuth();
  const allowed = useCan("notifications.neighbours", true);
  const [open, setOpen] = useState(false);
  const [radius, setRadius] = useState<number>(1000);
  const radiusId = useId();
  const q = useQuery({
    queryKey: ["notifications", "neighbours", orgId, radius],
    queryFn: ({ signal }) => api.institutionNeighbours(orgId, radius, signal),
    enabled: open,
  });
  if (!allowed || !canDraftMessage(user?.identity.roles ?? [], "alert"))
    return null;
  if (!open)
    return (
      <p>
        <button
          type="button"
          className="btn btn--small"
          onClick={() => setOpen(true)}
        >
          {t("notify.neighbours.open")}
        </button>
      </p>
    );
  return (
    <div className="neighbours">
      <h3 className="subhead">{t("notify.neighbours.title")}</h3>
      <div className="field">
        <label htmlFor={radiusId}>{t("notify.neighbours.radius")}</label>
        <select
          id={radiusId}
          value={radius}
          onChange={(e) => setRadius(Number(e.target.value))}
        >
          {RADII.map((r) => (
            <option key={r} value={r}>
              {t("notify.neighbours.meters", { n: fmt.number(r) })}
            </option>
          ))}
        </select>
      </div>
      {q.data &&
        (q.data.neighbours.length === 0 ? (
          <p className="muted">{t("notify.neighbours.none")}</p>
        ) : (
          <ul className="plain-list">
            {q.data.neighbours.map((n) => (
              <li key={n.id}>
                <span dir="auto">{n.name}</span>{" "}
                <span className="tag">{orgKindLabel(t, n.kind)}</span>{" "}
                <span className="muted">
                  {t("notify.neighbours.meters", {
                    n: fmt.number(n.distance_m),
                  })}
                </span>
              </li>
            ))}
          </ul>
        ))}
      <MutationError error={q.error} />
      <div className="actions">
        <button
          type="button"
          className="btn btn--primary btn--small"
          disabled={!q.data}
          onClick={() =>
            q.data &&
            void navigate(NEW_ALERT_PATH, {
              state: prefillFromNeighbours(q.data),
            })
          }
        >
          {t("notify.neighbours.draft", {
            n: fmt.number(q.data?.neighbours.length ?? 0),
          })}
        </button>
        <button
          type="button"
          className="btn btn--small btn--ghost"
          onClick={() => setOpen(false)}
        >
          {t("common.close")}
        </button>
      </div>
      <p className="hint">{t("notify.neighbours.hint")}</p>
    </div>
  );
}
