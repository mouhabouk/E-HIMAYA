// Who a rule of the administrator reaches (everyone, a role in every gouvernorat or one, an account), and one rule in
// force with its revoke button: shared by the systems page and the axes of the permissions page (2026-11-16).
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useId } from "react";
import { useTranslation } from "react-i18next";
import { useServices } from "../context/services";
import type { FeatureRule } from "../lib/features";
import { useGouvernorats, useLanguage } from "../lib/hooks";
import { localized } from "../lib/localized";
import { STAFF_ROLES } from "../lib/roles";

export type Target = {
  kind: "everyone" | "role" | "user";
  role: string;
  account: string;
  gouvernorat: string;
};

export function TargetFields({
  value,
  onChange,
  everyone,
}: {
  value: Target;
  onChange: (v: Target) => void;
  everyone: boolean;
}) {
  const { t } = useTranslation();
  const gouvernorats = useGouvernorats();
  const id = useId();
  return (
    <div className="perm-form__row">
      <div className="field">
        <label htmlFor={`${id}-kind`}>{t("systems.target")}</label>
        <select
          id={`${id}-kind`}
          value={value.kind}
          onChange={(e) =>
            onChange({ ...value, kind: e.target.value as Target["kind"] })
          }
        >
          {everyone && (
            <option value="everyone">{t("systems.everyone")}</option>
          )}
          <option value="role">{t("systems.role")}</option>
          <option value="user">{t("systems.account")}</option>
        </select>
      </div>
      {value.kind === "role" && (
        <>
          <div className="field">
            <label htmlFor={`${id}-role`}>{t("systems.role")}</label>
            <select
              id={`${id}-role`}
              value={value.role}
              onChange={(e) => onChange({ ...value, role: e.target.value })}
            >
              {STAFF_ROLES.map((r) => (
                <option key={r} value={r}>
                  {t(`roles.${r}`)}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor={`${id}-gov`}>{t("systems.gouvernorat")}</label>
            <select
              id={`${id}-gov`}
              value={value.gouvernorat}
              onChange={(e) =>
                onChange({ ...value, gouvernorat: e.target.value })
              }
            >
              <option value="">{t("systems.allGouvernorats")}</option>
              {gouvernorats.list.map((g) => (
                <option key={g.code} value={String(g.code)}>
                  {gouvernorats.nameOf(g.code)}
                </option>
              ))}
            </select>
          </div>
        </>
      )}
      {value.kind === "user" && (
        <div className="field">
          <label htmlFor={`${id}-acc`}>{t("systems.accountId")}</label>
          <input
            id={`${id}-acc`}
            dir="ltr"
            value={value.account}
            onChange={(e) => onChange({ ...value, account: e.target.value })}
          />
        </div>
      )}
    </div>
  );
}

export function targetBody(v: Target) {
  if (v.kind === "everyone")
    return { target_kind: "everyone" as const, target: "*" };
  if (v.kind === "role")
    return {
      target_kind: "role" as const,
      target: v.role,
      gouvernorat_code: v.gouvernorat ? Number(v.gouvernorat) : null,
    };
  return { target_kind: "user" as const, target: v.account.trim() };
}

export const NEW_TARGET: Target = {
  kind: "everyone",
  role: "operator",
  account: "",
  gouvernorat: "",
};

export function RuleLine({ rule }: { rule: FeatureRule }) {
  const { t } = useTranslation();
  const { api } = useServices();
  const qc = useQueryClient();
  const lang = useLanguage();
  const gouvernorats = useGouvernorats();
  const revoke = useMutation({
    mutationFn: () => api.revokeFeatureRule(rule.id, t("systems.revokeReason")),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["features"] }),
  });
  const who =
    rule.target_kind === "everyone"
      ? t("systems.everyone")
      : rule.target_kind === "role"
        ? `${t(`roles.${rule.target}`)}${rule.gouvernorat_code ? ` · ${gouvernorats.nameOf(rule.gouvernorat_code)}` : ""}`
        : (rule.target_name ?? rule.target);
  return (
    <li>
      <span className={`tag ${rule.effect === "suspend" ? "tag--verify" : ""}`}>
        {t(`systems.effect.${rule.effect}`)}
      </span>{" "}
      {who}
      {rule.message && (
        <span className="muted"> · «{localized(rule.message, lang)}»</span>
      )}
      <span className="muted"> · {rule.reason}</span>{" "}
      <button
        type="button"
        className="btn btn--small btn--danger"
        data-feature="permissions.delete"
        disabled={revoke.isPending}
        onClick={() => revoke.mutate()}
      >
        {t("systems.revoke")}
      </button>
    </li>
  );
}
