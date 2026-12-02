import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "../context/auth";
import { useServices } from "../context/services";
import { errorMessageKey } from "../lib/api";
import { useCan } from "../lib/features";
import { liaisonKeys, type BodyMode, type ContactBody } from "../lib/liaison";
import { Pill } from "./Icon";

/** Crisis management (0148): a body is contacted by phone (the default) or works inside the platform. The system
 * administrator alone switches it, with a reason; switching back deletes nothing. */
export function BodyModeSwitch({ body }: { body: ContactBody }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const { user } = useAuth();
  const qc = useQueryClient();
  const id = useId();
  const roles = user?.identity.roles ?? [];
  const can = useCan(
    "liaison.body_mode",
    roles.includes("sysadmin") && (user?.identity.national ?? false),
  );
  const mode: BodyMode = body.mode ?? "contacted";
  const next: BodyMode = mode === "inside" ? "contacted" : "inside";
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("");
  const change = useMutation({
    mutationFn: () => api.liaisonBodyMode(body.id, next, reason.trim()),
    onSuccess: () => {
      setOpen(false);
      setReason("");
      void qc.invalidateQueries({ queryKey: liaisonKeys.all });
    },
  });
  return (
    <div className="body-mode">
      <Pill tone={mode === "inside" ? "green" : "slate"}>
        {t(`crisis.bodies.mode.${mode}`)}
      </Pill>
      {can && body.status === "active" && !open && (
        <button
          type="button"
          className="btn btn--small btn--ghost"
          data-feature="liaison.body_mode"
          onClick={() => setOpen(true)}
        >
          {t(`crisis.bodies.switchTo.${next}`)}
        </button>
      )}
      {open && (
        <div className="body-mode__form" data-feature="liaison.body_mode">
          <label htmlFor={`${id}-r`}>{t("crisis.bodies.modeReason")}</label>
          <input
            id={`${id}-r`}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
          />
          <button
            type="button"
            className="btn btn--small btn--primary"
            disabled={reason.trim().length < 5 || change.isPending}
            onClick={() => change.mutate()}
          >
            {t(`crisis.bodies.switchTo.${next}`)}
          </button>
          <button
            type="button"
            className="btn btn--small btn--ghost"
            onClick={() => setOpen(false)}
          >
            {t("common.cancel")}
          </button>
          {change.isError && (
            <p role="alert" className="field__error">
              {t(errorMessageKey(change.error))}
            </p>
          )}
        </div>
      )}
    </div>
  );
}
