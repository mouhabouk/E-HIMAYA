import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router";
import { useMutation } from "@tanstack/react-query";
import { useAuth } from "../context/auth";
import { useServices } from "../context/services";
import { useCan } from "../lib/features";
import { canDispatch } from "../lib/roles";
import { duplicateIds } from "./GroupingSection";
import { MutationError } from "./IncidentDecision";

/**
 * Report 19 (ب3): a watch tower's suggestion opens an intervention at the estimated place (the crossing of two towers
 * or the middle of one tower's view), with the tower's frame. Next to an open intervention, the room joins it.
 */
export function TowerInterventionButton({
  suggestionId,
  small = true,
}: {
  suggestionId: string;
  small?: boolean;
}) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { api } = useServices();
  const { user } = useAuth();
  const allowed = useCan("reports.from_tower", true);
  const [nearby, setNearby] = useState<string[] | null>(null);
  const open = useMutation({
    mutationFn: (incidentId: string | null) =>
      api.reportFromTower(suggestionId, incidentId),
    onSuccess: (out) =>
      void navigate(`/incidents/${encodeURIComponent(out.incident_id)}`),
    onError: (error) => setNearby(duplicateIds(error)),
  });
  if (!allowed || !canDispatch(user?.identity.roles ?? [])) return null;
  const size = small ? " btn--small" : "";
  return (
    <>
      <button
        type="button"
        className={`btn btn--primary${size}`}
        disabled={open.isPending}
        onClick={() => open.mutate(null)}
      >
        {t("towers.openIntervention")}
      </button>
      {nearby && nearby.length > 0 ? (
        <p className="hint">
          {t("towers.nearbyIntervention")}{" "}
          {nearby.map((id) => (
            <span key={id}>
              <Link to={`/incidents/${encodeURIComponent(id)}`}>
                {t("towers.nearbyOpen")}
              </Link>{" "}
              <button
                type="button"
                className={`btn${size}`}
                disabled={open.isPending}
                onClick={() => open.mutate(id)}
              >
                {t("towers.joinIntervention")}
              </button>
            </span>
          ))}
        </p>
      ) : (
        <MutationError error={open.error} />
      )}
    </>
  );
}
